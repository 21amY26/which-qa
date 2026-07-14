"""Cross-encoder passage reranker."""

from __future__ import annotations

import time
from typing import Sequence

from app.knowledge.retrieve import RetrievedChunk


class PassageReranker:
    def __init__(self, model_id: str = "cross-encoder/ms-marco-MiniLM-L-6-v2", device: str = "cpu"):
        from sentence_transformers import CrossEncoder

        self.model_id = model_id
        self.model = CrossEncoder(model_id, device=device)

    def rerank(
        self,
        query: str,
        chunks: Sequence[RetrievedChunk],
        top_k: int = 5,
    ) -> tuple[list[RetrievedChunk], float]:
        """Return top_k chunks sorted by cross-encoder score + latency_ms."""
        if not chunks:
            return [], 0.0

        pairs = [(query, c.chunk_text) for c in chunks]
        start = time.perf_counter()
        scores = self.model.predict(pairs)
        latency_ms = (time.perf_counter() - start) * 1000

        ranked = sorted(
            zip(chunks, scores),
            key=lambda x: float(x[1]),
            reverse=True,
        )
        out: list[RetrievedChunk] = []
        for rank, (chunk, score) in enumerate(ranked[:top_k], start=1):
            chunk.rerank_rank = rank
            chunk.rerank_score = round(float(score), 4)
            out.append(chunk)
        return out, round(latency_ms, 2)
