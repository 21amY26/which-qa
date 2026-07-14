"""Extractive QA over reranked passages (no generative LLM)."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Sequence

from app.knowledge.retrieve import RetrievedChunk

# Confidentiality blocklist inspired by rag.py SYSTEM_PROMPT categories.
_SENSITIVE_PATTERNS = [
    re.compile(p, re.I)
    for p in [
        r"\b(salary|compensation|bonus|severance)\b.{0,40}\b\d",
        r"\b(ssn|aadhaar|pan|passport)\b.{0,20}\d",
        r"\b(api[_ ]?key|password|oauth|connection string)\b",
        r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b",  # card-like
        r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",  # email in span (personal)
    ]
]


@dataclass
class QAResult:
    answer: str
    score: float
    source_chunk_id: str | None
    start: int | None = None
    end: int | None = None
    withheld: bool = False
    latency_ms: float = 0.0
    context_used: str = ""


class ExtractiveQAEngine:
    def __init__(
        self,
        model_id: str = "deepset/minilm-uncased-squad2",
        device: str = "cpu",
        score_threshold: float = 0.05,
        max_answer_chars: int = 800,
    ):
        from transformers import pipeline

        self.model_id = model_id
        self.score_threshold = score_threshold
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

        # Concatenate top-k with separators; track offsets for attribution.
        parts: list[str] = []
        spans: list[tuple[int, int, RetrievedChunk]] = []
        cursor = 0
        for c in chunks:
            text = (c.chunk_text or "").strip()
            if not text:
                continue
            if parts:
                sep = "\n\n"
                cursor += len(sep)
                parts.append(sep)
            start = cursor
            parts.append(text)
            cursor += len(text)
            spans.append((start, cursor, c))

        context = "".join(parts)
        start_t = time.perf_counter()
        raw = self.qa(question=query, context=context)
        latency_ms = (time.perf_counter() - start_t) * 1000

        score = float(raw.get("score") or 0.0)
        answer = (raw.get("answer") or "").strip()
        ans_start = int(raw.get("start") or 0)
        ans_end = int(raw.get("end") or 0)

        if score < self.score_threshold or not answer:
            return QAResult(
                answer=(
                    "I found related policy documents, but could not extract a "
                    "confident answer. Please rephrase or ask about a specific policy section."
                ),
                score=round(score, 6),
                source_chunk_id=None,
                latency_ms=round(latency_ms, 2),
                context_used=context[:2000],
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
                context_used=context[:2000],
            )

        source_id = None
        for s, e, chunk in spans:
            if s <= ans_start < e:
                source_id = chunk.chunk_id
                break

        return QAResult(
            answer=answer,
            score=round(score, 4),
            source_chunk_id=source_id,
            start=ans_start,
            end=ans_end,
            latency_ms=round(latency_ms, 2),
            context_used=context[:2000],
        )
