"""Multi-span extractive QA — gather complementary spans, then format.

Designed for questions whose answer lives across several retrieved chunks
(e.g. leave types). Unlike single-span engines, this:

  1. Accepts long user queries (truncate only to model capacity, never reject).
  2. Runs extractive QA on **each** reranked chunk using full seq budget.
  3. Keeps **multiple** high-scoring spans (deduped), expands each to a
     sentence/clause for detail.
  4. Joins them into one answer (bullets when list-like / multi-span).

Still no generative LLM — only span extraction + rule-based formatting.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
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

_LIST_QUERY = re.compile(
    r"\b("
    r"all|list|types?|kinds?|different|various|available|eligible|"
    r"what\s+(leave|leaves|policies)|which\s+(leave|leaves)|"
    r"leave\s+types?|types?\s+of\s+leave"
    r")\b",
    re.I,
)


@dataclass
class _SpanHit:
    answer: str
    score: float
    chunk_id: str
    document_title: str
    start: int
    end: int


class MultiSpanExtractiveQAEngine:
    def __init__(
        self,
        model_id: str = "deepset/minilm-uncased-squad2",
        device: str = "cpu",
        score_threshold: float = 0.01,
        max_seq_len: int = 384,
        max_answer_len: int = 128,
        max_query_chars: int = 2000,
        max_answer_chars: int = 2000,
        max_spans: int = 6,
        min_span_score: float = 0.02,
        list_score_ratio: float = 0.35,
    ):
        from transformers import pipeline

        self.model_id = model_id
        self.score_threshold = score_threshold
        self.max_seq_len = max_seq_len
        self.max_answer_len = max_answer_len
        # Soft truncate only — large enough that normal chat queries pass intact.
        self.max_query_chars = max_query_chars
        self.max_answer_chars = max_answer_chars
        self.max_spans = max_spans
        self.min_span_score = min_span_score
        self.list_score_ratio = list_score_ratio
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

    @staticmethod
    def _is_list_query(query: str) -> bool:
        return bool(_LIST_QUERY.search(query or ""))

    def _fit_query(self, query: str) -> str:
        q = (query or "").strip()
        if len(q) <= self.max_query_chars:
            return q
        return q[: self.max_query_chars].rstrip()

    @staticmethod
    def _expand_to_sentence(context: str, start: int, end: int) -> str:
        """Grow the span to nearest sentence boundaries for fuller detail."""
        if not context or start < 0 or end > len(context) or start >= end:
            return (context[start:end] if context else "").strip()

        # Prefer expanding from a section label "Title: ..." if present nearby.
        left = start
        while left > 0 and context[left - 1] not in ".!?\n":
            left -= 1
            if start - left > 400:
                break
        right = end
        while right < len(context) and context[right] not in ".!?\n":
            right += 1
            if right - end > 400:
                break
        if right < len(context) and context[right] in ".!?":
            right += 1
        expanded = context[left:right].strip()
        # If expansion balloons past a heading-like line, prefer from last caption.
        if ":" in expanded[:80]:
            # Keep from start of that labeled clause when span sits inside it.
            pass
        return expanded or context[start:end].strip()

    @staticmethod
    def _normalize(text: str) -> str:
        return re.sub(r"\s+", " ", (text or "").strip().lower())

    def _dedupe(self, hits: list[_SpanHit]) -> list[_SpanHit]:
        hits = sorted(hits, key=lambda h: h.score, reverse=True)
        kept: list[_SpanHit] = []
        for hit in hits:
            norm = self._normalize(hit.answer)
            if len(norm) < 3:
                continue
            dominated = False
            for i, prev in enumerate(kept):
                pnorm = self._normalize(prev.answer)
                if norm == pnorm or norm in pnorm:
                    dominated = True
                    break
                if pnorm in norm and len(norm) > len(pnorm) + 8:
                    # Longer span subsumes a shorter one — replace.
                    kept[i] = hit
                    dominated = True
                    break
            if not dominated:
                kept.append(hit)
        return kept

    def _format_answer(self, query: str, hits: list[_SpanHit]) -> str:
        if not hits:
            return (
                "I found related policy documents, but could not extract a "
                "confident answer. Please rephrase or ask about a specific policy section."
            )
        list_mode = self._is_list_query(query) or len(hits) > 1
        if list_mode and len(hits) > 1:
            lines = [f"- {h.answer.strip()}" for h in hits[: self.max_spans]]
            text = "\n".join(lines)
        else:
            # Single best detailed span (sentence-expanded).
            text = hits[0].answer.strip()
        if len(text) > self.max_answer_chars:
            text = text[: self.max_answer_chars].rstrip() + "…"
        return text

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

        question = self._fit_query(query)
        start_t = time.perf_counter()
        hits: list[_SpanHit] = []

        for chunk in chunks:
            context = (chunk.chunk_text or "").strip()
            if not context:
                continue
            # Fit passage into remaining model window (chars ≈ 4 * tokens).
            q_budget = max(32, len(question) // 3 + 24)
            max_ctx_chars = max(128, (self.max_seq_len - q_budget) * 4)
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
            if not answer_text:
                continue
            score = float(raw.get("score") or 0.0)
            if score < self.min_span_score:
                continue
            ans_start = int(raw.get("start") or 0)
            ans_end = int(raw.get("end") or 0)
            expanded = self._expand_to_sentence(context, ans_start, ans_end)
            if not expanded:
                expanded = answer_text
            hits.append(
                _SpanHit(
                    answer=expanded,
                    score=score,
                    chunk_id=chunk.chunk_id,
                    document_title=chunk.document_title,
                    start=ans_start,
                    end=ans_end,
                )
            )

        latency_ms = (time.perf_counter() - start_t) * 1000
        hits = self._dedupe(hits)

        if not hits:
            return QAResult(
                answer=(
                    "I found related policy documents, but could not extract a "
                    "confident answer. Please rephrase or ask about a specific policy section."
                ),
                score=0.0,
                source_chunk_id=None,
                latency_ms=round(latency_ms, 2),
            )

        best_score = hits[0].score
        # Keep complementary spans within a score band of the best (or all for list Qs).
        if self._is_list_query(query):
            selected = [h for h in hits if h.score >= self.min_span_score][: self.max_spans]
        else:
            floor = max(self.min_span_score, best_score * self.list_score_ratio)
            selected = [h for h in hits if h.score >= floor][: self.max_spans]
            # For single-fact questions, still prefer one detailed span when nothing else
            # is close — but keep near-ties for coverage.
            if len(selected) == 1:
                selected = hits[:1]

        if best_score < self.score_threshold and not self._is_list_query(query):
            return QAResult(
                answer=(
                    "I found related policy documents, but could not extract a "
                    "confident answer. Please rephrase or ask about a specific policy section."
                ),
                score=round(best_score, 6),
                source_chunk_id=None,
                latency_ms=round(latency_ms, 2),
            )

        answer = self._format_answer(query, selected)
        if self._is_sensitive(answer):
            return QAResult(
                answer=(
                    "Some details from the source were withheld as they fall under "
                    "our confidentiality rules."
                ),
                score=best_score,
                source_chunk_id=None,
                withheld=True,
                latency_ms=round(latency_ms, 2),
            )

        return QAResult(
            answer=answer,
            score=round(best_score, 4),
            source_chunk_id=selected[0].chunk_id,
            start=selected[0].start,
            end=selected[0].end,
            latency_ms=round(latency_ms, 2),
            context_used="; ".join(h.chunk_id for h in selected),
        )
