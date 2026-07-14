"""Scoped retrieval: pgvector (optional) + local fixture fallback for offline eval."""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from app.routing.corpus_map import ScopeFilter

logger = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    chunk_id: str
    chunk_text: str
    document_title: str
    source_path: str
    source_type: str = "fixture"
    vector_rank: int | None = None
    vector_score: float | None = None
    rerank_rank: int | None = None
    rerank_score: float | None = None
    section_heading: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "chunk_text": self.chunk_text,
            "document_title": self.document_title,
            "source_path": self.source_path,
            "source_type": self.source_type,
            "vector_rank": self.vector_rank,
            "vector_score": self.vector_score,
            "rerank_rank": self.rerank_rank,
            "rerank_score": self.rerank_score,
            "section_heading": self.section_heading,
            "metadata": self.metadata,
        }


class Retriever(ABC):
    @abstractmethod
    def retrieve(
        self,
        query: str,
        scopes: Sequence[ScopeFilter],
        top_n: int = 20,
    ) -> list[RetrievedChunk]:
        ...


def _chunk_matches_scopes(chunk: dict[str, Any], scopes: Sequence[ScopeFilter]) -> bool:
    if not scopes:
        return False
    path = chunk.get("source_path") or chunk.get("path") or ""
    title = chunk.get("document_title") or chunk.get("title") or ""
    filename = Path(path).name or title
    return any(scope.matches_path(path, filename) for scope in scopes)


def _cosine_topk(
    query_vec: np.ndarray,
    matrix: np.ndarray,
    top_n: int,
) -> list[tuple[int, float]]:
    if matrix.size == 0:
        return []
    q = query_vec / (np.linalg.norm(query_vec) + 1e-9)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True) + 1e-9
    sims = (matrix / norms) @ q
    k = min(top_n, len(sims))
    idx = np.argpartition(-sims, kth=k - 1)[:k]
    idx = idx[np.argsort(-sims[idx])]
    return [(int(i), float(sims[i])) for i in idx]


class LocalFixtureRetriever(Retriever):
    """Numpy cosine over fixture chunks keyed by SharePoint-style paths.

    Embeddings are computed lazily with sentence-transformers so offline eval
    works without Postgres/pgvector. Fixture passages are placeholders for eval,
    not real SharePoint content.
    """

    def __init__(
        self,
        fixture_path: str | Path,
        embedding_model_id: str = "sentence-transformers/all-MiniLM-L6-v2",
        device: str = "cpu",
    ):
        self.fixture_path = Path(fixture_path)
        self.embedding_model_id = embedding_model_id
        self.device = device
        self._chunks: list[dict[str, Any]] = []
        self._embeddings: np.ndarray | None = None
        self._model = None
        self._load_chunks()

    def _load_chunks(self) -> None:
        if not self.fixture_path.exists():
            raise FileNotFoundError(
                f"Fixture corpus not found: {self.fixture_path}. "
                "Create eval/fixtures/corpus_chunks.jsonl for offline retrieval."
            )
        chunks: list[dict[str, Any]] = []
        with open(self.fixture_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                chunks.append(json.loads(line))
        self._chunks = chunks
        logger.info("Loaded %d fixture chunks from %s", len(chunks), self.fixture_path)

    def _ensure_embeddings(self) -> None:
        if self._embeddings is not None:
            return
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(self.embedding_model_id, device=self.device)
        texts = [c.get("chunk_text") or "" for c in self._chunks]
        emb = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        self._embeddings = np.asarray(emb, dtype=np.float32)

    def retrieve(
        self,
        query: str,
        scopes: Sequence[ScopeFilter],
        top_n: int = 20,
    ) -> list[RetrievedChunk]:
        if not scopes:
            return []
        self._ensure_embeddings()
        assert self._model is not None and self._embeddings is not None

        eligible_idx = [
            i for i, c in enumerate(self._chunks) if _chunk_matches_scopes(c, scopes)
        ]
        if not eligible_idx:
            return []

        sub_matrix = self._embeddings[eligible_idx]
        q_vec = np.asarray(
            self._model.encode([query], normalize_embeddings=True, show_progress_bar=False)[0],
            dtype=np.float32,
        )
        ranked = _cosine_topk(q_vec, sub_matrix, top_n)

        results: list[RetrievedChunk] = []
        for rank, (local_i, score) in enumerate(ranked, start=1):
            c = self._chunks[eligible_idx[local_i]]
            results.append(
                RetrievedChunk(
                    chunk_id=str(c.get("chunk_id") or f"fixture-{eligible_idx[local_i]}"),
                    chunk_text=c.get("chunk_text") or "",
                    document_title=c.get("document_title") or Path(c.get("source_path", "")).name,
                    source_path=c.get("source_path") or "",
                    source_type=c.get("source_type") or "fixture",
                    vector_rank=rank,
                    vector_score=round(score, 4),
                    section_heading=c.get("section_heading"),
                    metadata={"scope_hint": c.get("scope"), "fixture": True},
                )
            )
        return results


class LocalIndexRetriever(Retriever):
    """Self-contained local backend: embeds + indexes data/policies/ with numpy cosine sim.

    This is the "local" `RETRIEVAL_BACKEND`. No Postgres/pgvector required. Build (or load
    a cached) index via `app.knowledge.ingest.build_index` and serve scoped top-N cosine
    similarity search — the same interface `PgVectorRetriever` implements for the
    `postgres` backend, so the rest of the pipeline (reranker, QA, formatter) is identical
    regardless of which backend produced the chunks. See `data/policies/README.md`.
    """

    def __init__(
        self,
        policies_dir: str | Path,
        cache_dir: str | Path,
        embedding_model_id: str = "sentence-transformers/all-MiniLM-L6-v2",
        device: str = "cpu",
        force_rebuild: bool = False,
    ):
        from app.knowledge.ingest import build_index

        self.policies_dir = Path(policies_dir)
        self.cache_dir = Path(cache_dir)
        self.embedding_model_id = embedding_model_id
        self.device = device
        self._model = None

        self._chunks, self._embeddings = build_index(
            policies_dir=self.policies_dir,
            cache_dir=self.cache_dir,
            embedding_model_id=embedding_model_id,
            device=device,
            force=force_rebuild,
        )
        logger.info(
            "LocalIndexRetriever ready: %d chunks from %s",
            len(self._chunks),
            self.policies_dir,
        )

    def _ensure_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.embedding_model_id, device=self.device)
        return self._model

    def num_chunks_in_scope(self, scopes: Sequence[ScopeFilter]) -> int:
        return sum(1 for c in self._chunks if _chunk_matches_scopes(c, scopes))

    def retrieve(
        self,
        query: str,
        scopes: Sequence[ScopeFilter],
        top_n: int = 20,
    ) -> list[RetrievedChunk]:
        if not scopes or not self._chunks:
            return []

        eligible_idx = [
            i for i, c in enumerate(self._chunks) if _chunk_matches_scopes(c, scopes)
        ]
        if not eligible_idx:
            return []

        model = self._ensure_model()
        sub_matrix = self._embeddings[eligible_idx]
        q_vec = np.asarray(
            model.encode([query], normalize_embeddings=True, show_progress_bar=False)[0],
            dtype=np.float32,
        )
        ranked = _cosine_topk(q_vec, sub_matrix, top_n)

        results: list[RetrievedChunk] = []
        for rank, (local_i, score) in enumerate(ranked, start=1):
            c = self._chunks[eligible_idx[local_i]]
            results.append(
                RetrievedChunk(
                    chunk_id=str(c.get("chunk_id") or f"local-{eligible_idx[local_i]}"),
                    chunk_text=c.get("chunk_text") or "",
                    document_title=c.get("document_title") or Path(c.get("source_path", "")).name,
                    source_path=c.get("source_path") or "",
                    source_type=c.get("source_type") or "local_txt",
                    vector_rank=rank,
                    vector_score=round(score, 4),
                    section_heading=c.get("section_heading"),
                    metadata={"backend": "local"},
                )
            )
        return results


class PgVectorRetriever(Retriever):
    """Scoped pgvector retrieval adapted from rag.py (no LLM generation).

    Requires:
      DATABASE_URL — async SQLAlchemy URL (postgresql+asyncpg://...)
      PROJECT_ID — UUID of the knowledge project
      EMBEDDING_MODEL_ID — must match the model used at index time
      app.services.embeddings.generate_embedding — from the older app stack

    When those are unavailable, use LocalFixtureRetriever instead.
    """

    def __init__(
        self,
        database_url: str,
        project_id: str,
        embedding_model_id: str = "sentence-transformers/all-MiniLM-L6-v2",
    ):
        self.database_url = database_url
        self.project_id = project_id
        self.embedding_model_id = embedding_model_id
        self._embedder = None

    def _embed(self, query: str) -> list[float]:
        # Prefer older app embedding service when present; else sentence-transformers.
        try:
            import asyncio
            from app.services.embeddings import generate_embedding  # type: ignore

            return asyncio.get_event_loop().run_until_complete(generate_embedding(query))
        except Exception:
            from sentence_transformers import SentenceTransformer

            if self._embedder is None:
                self._embedder = SentenceTransformer(self.embedding_model_id)
            vec = self._embedder.encode([query], normalize_embeddings=True)[0]
            return [float(x) for x in vec]

    def retrieve(
        self,
        query: str,
        scopes: Sequence[ScopeFilter],
        top_n: int = 20,
    ) -> list[RetrievedChunk]:
        if not scopes:
            return []

        import asyncio

        return asyncio.run(self._aretrieve(query, scopes, top_n))

    async def _aretrieve(
        self,
        query: str,
        scopes: Sequence[ScopeFilter],
        top_n: int,
    ) -> list[RetrievedChunk]:
        from sqlalchemy import text
        from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
        from sqlalchemy.orm import sessionmaker

        query_embedding = self._embed(query)
        embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"

        # Path/title filters derived from corpus scopes.
        path_clauses: list[str] = []
        params: dict[str, Any] = {
            "embedding": embedding_str,
            "project_id": str(self.project_id),
            "top_n": top_n,
        }
        for i, scope in enumerate(scopes):
            for j, prefix in enumerate(scope.path_prefixes):
                key = f"path_{i}_{j}"
                path_clauses.append(
                    f"(COALESCE(psf.file_path, d.title, '') ILIKE :{key})"
                )
                params[key] = f"%{prefix}%"
            for j, token in enumerate(scope.filename_contains):
                key = f"fn_{i}_{j}"
                path_clauses.append(
                    f"(COALESCE(psf.file_path, d.title, '') ILIKE :{key})"
                )
                params[key] = f"%{token}%"

        scope_sql = " OR ".join(path_clauses) if path_clauses else "FALSE"

        sql = text(f"""
            SELECT
                dc.id AS chunk_id,
                dc.chunk_text,
                dc.chunk_index,
                d.title AS document_title,
                d.source_type,
                COALESCE(psf.file_path, d.title) AS source_path,
                dc.embedding <=> :embedding AS distance
            FROM document_chunks dc
            JOIN documents d ON d.id = dc.document_id
            LEFT JOIN project_sharepoint_files psf ON psf.document_id = d.id
            WHERE d.project_id = :project_id
              AND dc.embedding IS NOT NULL
              AND (
                    d.source_type::text != 'sharepoint_file'
                    OR (psf.id IS NOT NULL AND psf.is_deleted = FALSE)
              )
              AND ({scope_sql})
            ORDER BY dc.embedding <=> :embedding
            LIMIT :top_n
        """)

        engine = create_async_engine(self.database_url, echo=False)
        async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        try:
            async with async_session() as db:
                result = await db.execute(sql, params)
                rows = result.fetchall()
        finally:
            await engine.dispose()

        out: list[RetrievedChunk] = []
        for rank, row in enumerate(rows, start=1):
            distance = float(row.distance)
            out.append(
                RetrievedChunk(
                    chunk_id=str(row.chunk_id),
                    chunk_text=row.chunk_text or "",
                    document_title=row.document_title or "",
                    source_path=row.source_path or "",
                    source_type=str(row.source_type or "sharepoint_file"),
                    vector_rank=rank,
                    vector_score=round(1.0 - distance, 4),
                )
            )
        return out


def build_retriever(
    *,
    backend: str = "local",
    policies_dir: str | Path | None = None,
    policies_index_cache_dir: str | Path | None = None,
    fixture_path: str | Path | None = None,
    embedding_model_id: str = "sentence-transformers/all-MiniLM-L6-v2",
    device: str = "cpu",
    database_url: str | None = None,
    project_id: str | None = None,
    use_local: bool | None = None,
) -> Retriever:
    """Select a retrieval backend by config (`RETRIEVAL_BACKEND=local|postgres`).

    `use_local` is a deprecated boolean override kept for backward compatibility; when
    set it takes precedence over `backend` (True -> local, False -> postgres, provided
    database_url/project_id are present).
    """
    resolved_backend = backend
    if use_local is not None:
        resolved_backend = "local" if use_local else "postgres"

    if resolved_backend == "postgres":
        if database_url and project_id:
            logger.info("Using PgVectorRetriever (RETRIEVAL_BACKEND=postgres)")
            return PgVectorRetriever(
                database_url=database_url,
                project_id=project_id,
                embedding_model_id=embedding_model_id,
            )
        logger.warning(
            "RETRIEVAL_BACKEND=postgres but DATABASE_URL/PROJECT_ID missing; "
            "falling back to local backend."
        )

    if policies_dir is not None:
        logger.info("Using LocalIndexRetriever over %s (RETRIEVAL_BACKEND=local)", policies_dir)
        return LocalIndexRetriever(
            policies_dir=policies_dir,
            cache_dir=policies_index_cache_dir or (Path(policies_dir) / ".index_cache"),
            embedding_model_id=embedding_model_id,
            device=device,
        )

    logger.info("Using LocalFixtureRetriever (%s)", fixture_path)
    return LocalFixtureRetriever(
        fixture_path=fixture_path,
        embedding_model_id=embedding_model_id,
        device=device,
    )


# Soft-delete / non-text guard used by ingest docs (referenced for completeness).
NON_TEXT_EXTENSIONS = {".mp4", ".xspf", ".mov", ".avi", ".mkv"}


def is_indexable_path(path: str) -> bool:
    ext = Path(path).suffix.lower()
    return ext not in NON_TEXT_EXTENSIONS
