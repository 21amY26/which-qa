"""Runtime configuration for the knowledge-path QA stack."""

from __future__ import annotations

import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Paths
    repo_root: Path = _REPO_ROOT
    intent_model_dir: Path = (
        _REPO_ROOT
        / "model_results"
        / "minilm_multitask_results"
        / "minilm_multitask"
    )
    corpus_scopes_path: Path = _REPO_ROOT / "config" / "corpus_scopes.yaml"
    fixture_corpus_path: Path = _REPO_ROOT / "eval" / "fixtures" / "corpus_chunks.jsonl"
    # Local backend corpus: synthetic placeholder tree (see data/policies/README.md).
    policies_dir: Path = _REPO_ROOT / "data" / "policies"
    policies_index_cache_dir: Path = _REPO_ROOT / "data" / "policies" / ".index_cache"

    # Models
    reranker_model_id: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    qa_model_id: str = "deepset/minilm-uncased-squad2"
    # Must match the embedding model used when chunks were indexed in pgvector.
    embedding_model_id: str = "sentence-transformers/all-MiniLM-L6-v2"

    # Retrieval / QA knobs
    # TOP_N is adaptive: the pipeline clamps this to the number of chunks actually
    # available in a resolved scope, so a small synthetic corpus doesn't fail —
    # see KnowledgePipeline._effective_top_n(). 20 is the plan's default for a
    # real-sized corpus.
    retrieve_top_n: int = 20
    rerank_top_k: int = 5
    intent_confidence_floor: float = 0.25
    # QA score threshold: empirically, deepset/minilm-uncased-squad2's pipeline score
    # (joint start/end softmax probability over the *concatenated multi-chunk* context)
    # is poorly calibrated as an absolute confidence signal here — correct short-span
    # answers were observed scoring anywhere from ~0.94 down to ~0.0001, while clearly
    # off-topic queries typically score ~0.0000. 0.01 is chosen to reject definitive
    # no-match cases while erring on the side of surfacing an answer + citations (the
    # user can verify against the cited chunk). See eval_results/ for the observed score
    # distribution; retune once real production query logs are available.
    qa_score_threshold: float = 0.01
    max_answer_chars: int = 800

    # Length-capped pipeline knobs (used when pipeline_mode == "length_capped").
    # Input: user query must fit under max_query_chars; QA context respects
    # tokenizer max_seq_len (MiniLM-SQuAD ~384). Output: max_answer_len tokens
    # from the HF QA head plus a hard max_answer_chars_capped character cap.
    max_query_chars: int = 500
    max_seq_len: int = 384
    max_answer_len: int = 64
    max_answer_chars_capped: int = 300
    pipeline_mode: str = "default"  # "default" | "length_capped" | "multi_span"

    # Multi-span pipeline: accept large user input (soft truncate only), extract
    # spans from each reranked chunk, aggregate complementary bits into one answer.
    multi_span_max_query_chars: int = 2000
    multi_span_max_seq_len: int = 384
    multi_span_max_answer_len: int = 128
    multi_span_max_answer_chars: int = 2000
    multi_span_max_spans: int = 6
    multi_span_min_span_score: float = 0.02

    # Retrieval backend: "local" (self-contained data/policies/ index, default,
    # runs with no external services) or "postgres" (adapted rag.py-style scoped
    # pgvector query — requires database_url + project_id).
    retrieval_backend: str = "local"

    # Database (optional — only used when retrieval_backend == "postgres")
    database_url: str | None = None
    project_id: str | None = None
    # Deprecated alias, kept for backward compatibility with earlier configs;
    # retrieval_backend takes precedence when both are set explicitly via env.
    use_local_retriever: bool = True

    # Device: "cpu" | "cuda" | "auto"
    device: str = "cpu"


def get_settings() -> Settings:
    """Load settings; env vars override defaults (e.g. DATABASE_URL, USE_LOCAL_RETRIEVER)."""
    settings = Settings(
        database_url=os.getenv("DATABASE_URL") or None,
        project_id=os.getenv("PROJECT_ID") or None,
        use_local_retriever=_env_bool("USE_LOCAL_RETRIEVER", True),
        retrieval_backend=os.getenv("RETRIEVAL_BACKEND", "local").strip().lower(),
        device=os.getenv("DEVICE", "cpu"),
        retrieve_top_n=int(os.getenv("RETRIEVE_TOP_N", "20")),
        rerank_top_k=int(os.getenv("RERANK_TOP_K", "5")),
        intent_confidence_floor=float(os.getenv("INTENT_CONFIDENCE_FLOOR", "0.25")),
        qa_score_threshold=float(os.getenv("QA_SCORE_THRESHOLD", "0.01")),
        embedding_model_id=os.getenv(
            "EMBEDDING_MODEL_ID",
            "sentence-transformers/all-MiniLM-L6-v2",
        ),
        reranker_model_id=os.getenv(
            "RERANKER_MODEL_ID",
            "cross-encoder/ms-marco-MiniLM-L-6-v2",
        ),
        qa_model_id=os.getenv("QA_MODEL_ID", "deepset/minilm-uncased-squad2"),
        max_answer_chars=int(os.getenv("MAX_ANSWER_CHARS", "800")),
        max_query_chars=int(os.getenv("MAX_QUERY_CHARS", "500")),
        max_seq_len=int(os.getenv("MAX_SEQ_LEN", "384")),
        max_answer_len=int(os.getenv("MAX_ANSWER_LEN", "64")),
        max_answer_chars_capped=int(os.getenv("MAX_ANSWER_CHARS_CAPPED", "300")),
        pipeline_mode=os.getenv("PIPELINE_MODE", "default").strip().lower(),
        multi_span_max_query_chars=int(os.getenv("MULTI_SPAN_MAX_QUERY_CHARS", "2000")),
        multi_span_max_seq_len=int(os.getenv("MULTI_SPAN_MAX_SEQ_LEN", "384")),
        multi_span_max_answer_len=int(os.getenv("MULTI_SPAN_MAX_ANSWER_LEN", "128")),
        multi_span_max_answer_chars=int(os.getenv("MULTI_SPAN_MAX_ANSWER_CHARS", "2000")),
        multi_span_max_spans=int(os.getenv("MULTI_SPAN_MAX_SPANS", "6")),
        multi_span_min_span_score=float(os.getenv("MULTI_SPAN_MIN_SPAN_SCORE", "0.02")),
    )
    intent_override = os.getenv("INTENT_MODEL_DIR")
    if intent_override:
        settings.intent_model_dir = Path(intent_override)
    scopes_override = os.getenv("CORPUS_SCOPES_PATH")
    if scopes_override:
        settings.corpus_scopes_path = Path(scopes_override)
    fixture_override = os.getenv("FIXTURE_CORPUS_PATH")
    if fixture_override:
        settings.fixture_corpus_path = Path(fixture_override)
    policies_override = os.getenv("POLICIES_DIR")
    if policies_override:
        settings.policies_dir = Path(policies_override)
        settings.policies_index_cache_dir = Path(policies_override) / ".index_cache"
    return settings


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}
