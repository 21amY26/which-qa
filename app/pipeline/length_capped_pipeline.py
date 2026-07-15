"""Length-capped knowledge path: same flow, with hard input/output budgets.

Differences vs default KnowledgePipeline:
  - Rejects queries longer than max_query_chars
  - Uses LengthCappedExtractiveQAEngine (per-chunk QA within max_seq_len,
    max_answer_len tokens, max_answer_chars_capped for the final string)
  - Surfaces length limits in the response routing/debug metadata
"""

from __future__ import annotations

import time
from typing import Any

from app.config import Settings, get_settings
from app.knowledge.qa_engine_length_capped import LengthCappedExtractiveQAEngine
from app.pipeline.knowledge_pipeline import KnowledgePipeline


class LengthCappedKnowledgePipeline(KnowledgePipeline):
    """Knowledge pipeline with explicit max input/output lengths."""

    def __init__(
        self,
        settings: Settings | None = None,
        **kwargs: Any,
    ):
        settings = settings or get_settings()
        object.__setattr__(settings, "pipeline_mode", "length_capped")
        super().__init__(settings=settings, **kwargs)

    def _ensure_qa(self) -> LengthCappedExtractiveQAEngine:  # type: ignore[override]
        if self._qa_engine is None or not isinstance(
            self._qa_engine, LengthCappedExtractiveQAEngine
        ):
            self._qa_engine = LengthCappedExtractiveQAEngine(
                model_id=self.settings.qa_model_id,
                device=self.settings.device,
                score_threshold=self.settings.qa_score_threshold,
                max_query_chars=self.settings.max_query_chars,
                max_seq_len=self.settings.max_seq_len,
                max_answer_len=self.settings.max_answer_len,
                max_answer_chars=self.settings.max_answer_chars_capped,
            )
        return self._qa_engine  # type: ignore[return-value]

    def ask(
        self,
        query: str,
        *,
        entities: dict[str, Any] | None = None,
        include_debug: bool = False,
    ) -> dict[str, Any]:
        total_start = time.perf_counter()
        q = (query or "").strip()
        max_q = self.settings.max_query_chars

        if len(q) > max_q:
            timings = {
                "classify_ms": 0.0,
                "retrieve_ms": 0.0,
                "rerank_ms": 0.0,
                "qa_ms": 0.0,
                "total_ms": round((time.perf_counter() - total_start) * 1000, 2),
            }
            msg = (
                f"Query exceeds max input length ({len(q)} > {max_q} characters). "
                "Please shorten your question and try again."
            )
            resp: dict[str, Any] = {
                "ok": False,
                "route": "reject",
                "message": msg,
                "answer": None,
                "answer_score": None,
                "citations": [],
                "sources": [],
                "routing": {
                    "domain": None,
                    "intent": None,
                    "domain_confidence": None,
                    "intent_confidence": None,
                    "source": None,
                    "response_type": None,
                    "corpus_scopes_used": [],
                    "reason": msg,
                    "top_intents": [],
                    "pipeline": "length_capped",
                    "max_query_chars": max_q,
                    "query_chars": len(q),
                    "max_seq_len": self.settings.max_seq_len,
                    "max_answer_len": self.settings.max_answer_len,
                    "max_answer_chars": self.settings.max_answer_chars_capped,
                },
                "timings_ms": timings,
                "query": q[:200],
            }
            if include_debug:
                resp["debug"] = {"input_rejected": True}
            return resp

        resp = super().ask(q, entities=entities, include_debug=include_debug)
        routing = resp.setdefault("routing", {})
        routing["pipeline"] = "length_capped"
        routing["max_query_chars"] = max_q
        routing["query_chars"] = len(q)
        routing["max_seq_len"] = self.settings.max_seq_len
        routing["max_answer_len"] = self.settings.max_answer_len
        routing["max_answer_chars"] = self.settings.max_answer_chars_capped
        return resp


def build_pipeline(
    mode: str = "default",
    settings: Settings | None = None,
) -> KnowledgePipeline:
    """Factory: mode is 'default', 'length_capped', or 'multi_span'."""
    from app.pipeline.multi_span_pipeline import MultiSpanKnowledgePipeline

    settings = settings or get_settings()
    mode = (mode or settings.pipeline_mode or "default").strip().lower()
    if mode in {"length_capped", "capped", "length-capped"}:
        return LengthCappedKnowledgePipeline(settings)
    if mode in {"multi_span", "multispan", "multi-span"}:
        return MultiSpanKnowledgePipeline(settings)
    return KnowledgePipeline(settings)
