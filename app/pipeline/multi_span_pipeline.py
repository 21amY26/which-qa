"""Multi-span knowledge path: full-capacity input + multi-chunk span aggregation.

Does not modify default or length_capped pipelines. Same classify → route →
retrieve → rerank spine; swaps in MultiSpanExtractiveQAEngine for the QA step.
"""

from __future__ import annotations

from typing import Any

from app.config import Settings, get_settings
from app.knowledge.qa_engine_multi_span import MultiSpanExtractiveQAEngine
from app.pipeline.knowledge_pipeline import KnowledgePipeline


class MultiSpanKnowledgePipeline(KnowledgePipeline):
    """Knowledge pipeline that aggregates extractive spans across chunks."""

    def __init__(
        self,
        settings: Settings | None = None,
        **kwargs: Any,
    ):
        settings = settings or get_settings()
        object.__setattr__(settings, "pipeline_mode", "multi_span")
        super().__init__(settings=settings, **kwargs)

    def _ensure_qa(self) -> MultiSpanExtractiveQAEngine:  # type: ignore[override]
        if self._qa_engine is None or not isinstance(
            self._qa_engine, MultiSpanExtractiveQAEngine
        ):
            self._qa_engine = MultiSpanExtractiveQAEngine(
                model_id=self.settings.qa_model_id,
                device=self.settings.device,
                score_threshold=self.settings.qa_score_threshold,
                max_seq_len=self.settings.multi_span_max_seq_len,
                max_answer_len=self.settings.multi_span_max_answer_len,
                max_query_chars=self.settings.multi_span_max_query_chars,
                max_answer_chars=self.settings.multi_span_max_answer_chars,
                max_spans=self.settings.multi_span_max_spans,
                min_span_score=self.settings.multi_span_min_span_score,
            )
        return self._qa_engine  # type: ignore[return-value]

    def ask(
        self,
        query: str,
        *,
        entities: dict[str, Any] | None = None,
        include_debug: bool = False,
    ) -> dict[str, Any]:
        resp = super().ask(query, entities=entities, include_debug=include_debug)
        routing = resp.setdefault("routing", {})
        routing["pipeline"] = "multi_span"
        routing["max_query_chars"] = self.settings.multi_span_max_query_chars
        routing["query_chars"] = len((query or "").strip())
        routing["max_seq_len"] = self.settings.multi_span_max_seq_len
        routing["max_answer_len"] = self.settings.multi_span_max_answer_len
        routing["max_answer_chars"] = self.settings.multi_span_max_answer_chars
        routing["max_spans"] = self.settings.multi_span_max_spans
        if resp.get("answer") and resp.get("routing", {}).get("qa_source_chunk_id"):
            # Surface that the answer may cite multiple chunk ids via context_used
            # (stored in QAResult.context_used as "; "-joined ids by the engine).
            pass
        return resp
