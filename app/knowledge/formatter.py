"""Response formatter with citations / sources."""

from __future__ import annotations

from typing import Any, Sequence

from app.knowledge.qa_engine import QAResult
from app.knowledge.retrieve import RetrievedChunk
from app.routing.router import RouteResult


def format_sources(chunks: Sequence[RetrievedChunk], limit: int = 5) -> list[dict[str, Any]]:
    sources: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for c in chunks:
        key = (c.document_title, c.source_path)
        if key in seen:
            continue
        seen.add(key)
        excerpt = (c.chunk_text or "")[:280]
        sources.append(
            {
                "document_title": c.document_title,
                "source_path": c.source_path,
                "chunk_id": c.chunk_id,
                "vector_rank": c.vector_rank,
                "vector_score": c.vector_score,
                "rerank_rank": c.rerank_rank,
                "rerank_score": c.rerank_score,
                "excerpt": excerpt,
            }
        )
        if len(sources) >= limit:
            break
    return sources


def format_response(
    *,
    query: str,
    route: RouteResult,
    qa: QAResult | None,
    retrieved: Sequence[RetrievedChunk] | None,
    reranked: Sequence[RetrievedChunk] | None,
    timings: dict[str, float],
    message: str | None = None,
) -> dict[str, Any]:
    if route.decision != "policy":
        return {
            "ok": False,
            "route": route.decision,
            "message": message or route.reason,
            "answer": None,
            "citations": [],
            "sources": [],
            "routing": {
                "domain": route.domain,
                "intent": route.intent,
                "domain_confidence": route.domain_confidence,
                "intent_confidence": route.intent_confidence,
                "source": route.source,
                "response_type": route.response_type,
                "corpus_scopes_used": [],
                "reason": route.reason,
                "top_intents": route.top_intents,
            },
            "timings_ms": timings,
        }

    reranked = list(reranked or [])
    retrieved = list(retrieved or [])
    citations = format_sources(reranked or retrieved)
    answer = qa.answer if qa else (message or "")
    return {
        "ok": True,
        "route": "policy",
        "message": message,
        "answer": answer,
        "answer_score": qa.score if qa else None,
        "citations": citations,
        "sources": citations,
        "routing": {
            "domain": route.domain,
            "intent": route.intent,
            "domain_confidence": route.domain_confidence,
            "intent_confidence": route.intent_confidence,
            "source": route.source,
            "response_type": route.response_type,
            "corpus_scopes_used": [s.name for s in route.scopes],
            "reason": route.reason,
            "top_intents": route.top_intents,
            "chunk_ids": [c.chunk_id for c in reranked],
            "rerank_scores": [c.rerank_score for c in reranked],
            "qa_source_chunk_id": qa.source_chunk_id if qa else None,
        },
        "debug": {
            "retrieved": [c.to_dict() for c in retrieved],
            "reranked": [c.to_dict() for c in reranked],
        },
        "timings_ms": timings,
        "query": query,
    }
