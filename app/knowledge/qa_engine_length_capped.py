"""Length-capped extractive QA — enforces max input/output budgets.

Unlike the default engine (which concatenates all reranked chunks into one
context), this engine:
  1. Runs QA **per chunk** so each (question, passage) pair fits `max_seq_len`
  2. Caps the user query to `max_query_chars` before tokenization
  3. Uses HuggingFace `max_answer_len` for the span head
  4. Hard-caps the returned answer string to `max_answer_chars`

Picks the highest-scoring span across chunks that clears the score threshold.
"""

from __future__ import annotations

import re
import time
from typing import Sequence

from app.knowledge.qa_engine import QAResult
from app.knowledge.retrieve import RetrievedChunk

_SENSITIVE_PATTERNS = [
    re.compile(p, re.I)
    for p in [
        r"\b(salary|compensation|bonus|severance)\b.{0,40}\b\d",
        r"\b(ssn|aadhaar|pan|passport)\b.{0,20}\d",
        r"\b(api[_ ]?key|password|oauth|connection string)\b",
        r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b",
        r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
    ]
]


class LengthCappedExtractiveQAEngine:
    def __init__(
        self,
        model_id: str = "deepset/minilm-uncased-squad2",
        device: str = "cpu",
        score_threshold: float = 0.05,
        max_query_chars: int = 500,
        max_seq_len: int = 384,
        max_answer_len: int = 64,
        max_answer_chars: int = 300,
    ):
        from transformers import pipeline

        self.model_id = model_id
        self.score_threshold = score_threshold
        self.max_query_chars = max_query_chars
        self.max_seq_len = max_seq_len
        self.max_answer_len = max_answer_len
        self.max_answer_chars = max_answer_chars
        device_idx = -1 if device == "cpu" else 0
        self.qa = pipeline(
            "question-answering",
            model=model_id,
            tokenizer=model_id,
            device=device_idx,
        )

    @staticmethod
    def _is_sensitive(text: str) -> bool:
        return any(p.search(text) for p in _SENSITIVE_PATTERNS)

    def _truncate_query(self, query: str) -> str:
        q = (query or "").strip()
        if len(q) <= self.max_query_chars:
            return q
        return q[: self.max_query_chars].rstrip()

    def answer(
        self,
        query: str,
        chunks: Sequence[RetrievedChunk],
    ) -> QAResult:
        if not chunks:
            return QAResult(
                answer="I could not find relevant policy content for that question.",
                score=0.0,
                source_chunk_id=None,
            )

        question = self._truncate_query(query)
        start_t = time.perf_counter()

        best: dict | None = None
        best_chunk: RetrievedChunk | None = None

        for chunk in chunks:
            context = (chunk.chunk_text or "").strip()
            if not context:
                continue
            # Truncate passage so question + context fit approx max_seq_len.
            # Leave headroom for question tokens + special tokens (~question chars/4 + 16).
            q_budget = max(32, len(question) // 3 + 16)
            max_ctx_chars = max(64, (self.max_seq_len - q_budget) * 4)
            if len(context) > max_ctx_chars:
                context = context[:max_ctx_chars].rstrip()

            raw = self.qa(
                question=question,
                context=context,
                max_seq_len=self.max_seq_len,
                max_answer_len=self.max_answer_len,
                handle_impossible_answer=True,
            )
            answer_text = (raw.get("answer") or "").strip()
            # SQuAD2 with handle_impossible_answer can return an empty span with a
            # high "no-answer" score — skip those so they don't win over real spans.
            if not answer_text:
                continue
            score = float(raw.get("score") or 0.0)
            if best is None or score > float(best.get("score") or 0.0):
                best = raw
                best_chunk = chunk

        latency_ms = (time.perf_counter() - start_t) * 1000

        if best is None:
            return QAResult(
                answer=(
                    "I found related policy documents, but could not extract a "
                    "confident answer. Please rephrase or ask about a specific policy section."
                ),
                score=0.0,
                source_chunk_id=None,
                latency_ms=round(latency_ms, 2),
            )

        score = float(best.get("score") or 0.0)
        answer = (best.get("answer") or "").strip()
        ans_start = int(best.get("start") or 0)
        ans_end = int(best.get("end") or 0)

        if score < self.score_threshold or not answer:
            return QAResult(
                answer=(
                    "I found related policy documents, but could not extract a "
                    "confident answer. Please rephrase or ask about a specific policy section."
                ),
                score=round(score, 6),
                source_chunk_id=None,
                latency_ms=round(latency_ms, 2),
                context_used=(best_chunk.chunk_text or "")[:500] if best_chunk else "",
            )

        if len(answer) > self.max_answer_chars:
            answer = answer[: self.max_answer_chars].rstrip() + "…"

        if self._is_sensitive(answer):
            return QAResult(
                answer=(
                    "Some details from the source were withheld as they fall under "
                    "our confidentiality rules."
                ),
                score=score,
                source_chunk_id=None,
                withheld=True,
                latency_ms=round(latency_ms, 2),
                context_used=(best_chunk.chunk_text or "")[:500] if best_chunk else "",
            )

        return QAResult(
            answer=answer,
            score=round(score, 4),
            source_chunk_id=best_chunk.chunk_id if best_chunk else None,
            start=ans_start,
            end=ans_end,
            latency_ms=round(latency_ms, 2),
            context_used=(best_chunk.chunk_text or "")[:500] if best_chunk else "",
        )
