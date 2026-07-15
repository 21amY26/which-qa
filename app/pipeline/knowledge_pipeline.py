"""End-to-end knowledge path: classify → route → retrieve → rerank → QA → format."""

from __future__ import annotations

import time
from typing import Any

from app.config import Settings, get_settings
from app.knowledge.formatter import format_response
from app.knowledge.qa_engine import ExtractiveQAEngine
from app.knowledge.rerank import PassageReranker
from app.knowledge.retrieve import Retriever, build_retriever
from app.nlu.classifier import IntentClassifier
from app.routing.corpus_map import CorpusMap
from app.routing.router import PolicyRouter


class KnowledgePipeline:
    def __init__(
        self,
        settings: Settings | None = None,
        *,
        classifier: IntentClassifier | None = None,
        router: PolicyRouter | None = None,
        retriever: Retriever | None = None,
        reranker: PassageReranker | None = None,
        qa_engine: ExtractiveQAEngine | None = None,
    ):
        self.settings = settings or get_settings()
        self.classifier = classifier or IntentClassifier(
            self.settings.intent_model_dir,
            device=self.settings.device,
        )
        self.corpus_map = CorpusMap(self.settings.corpus_scopes_path)
        self.router = router or PolicyRouter(
            self.corpus_map,
            confidence_floor=self.settings.intent_confidence_floor,
        )
        self.retriever = retriever or build_retriever(
            backend=self.settings.retrieval_backend,
            policies_dir=self.settings.policies_dir,
            policies_index_cache_dir=self.settings.policies_index_cache_dir,
            fixture_path=self.settings.fixture_corpus_path,
            embedding_model_id=self.settings.embedding_model_id,
            device=self.settings.device,
            database_url=self.settings.database_url,
            project_id=self.settings.project_id,
        )
        self._reranker = reranker
        self._qa_engine = qa_engine

    def _ensure_reranker(self) -> PassageReranker:
        if self._reranker is None:
            self._reranker = PassageReranker(
                model_id=self.settings.reranker_model_id,
                device=self.settings.device,
            )
        return self._reranker

    def _ensure_qa(self) -> ExtractiveQAEngine:
        if self._qa_engine is None:
            self._qa_engine = ExtractiveQAEngine(
                model_id=self.settings.qa_model_id,
                device=self.settings.device,
                score_threshold=self.settings.qa_score_threshold,
                max_answer_chars=self.settings.max_answer_chars,
            )
        return self._qa_engine

    def _effective_top_n(self, scopes: list[Any]) -> int:
        """Clamp configured TOP_N to the number of chunks actually in scope.

        The plan's TOP_N=20 default assumes a real-sized corpus; our synthetic corpus has
        far fewer chunks per scope, so we adapt rather than silently returning nothing
        (or erroring) when top_n exceeds the available candidate pool.
        """
        configured = self.settings.retrieve_top_n
        num_in_scope = getattr(self.retriever, "num_chunks_in_scope", None)
        if callable(num_in_scope):
            available = num_in_scope(scopes)
            if available:
                return max(1, min(configured, available))
        return configured

    def ask(
        self,
        query: str,
        *,
        entities: dict[str, Any] | None = None,
        include_debug: bool = False,
    ) -> dict[str, Any]:
        total_start = time.perf_counter()
        timings: dict[str, float] = {}

        t0 = time.perf_counter()
        classification = self.classifier.predict(query)
        timings["classify_ms"] = round((time.perf_counter() - t0) * 1000, 2)

        route = self.router.route(classification, entities)

        if route.decision == "reject":
            timings["retrieve_ms"] = 0.0
            timings["rerank_ms"] = 0.0
            timings["qa_ms"] = 0.0
            timings["total_ms"] = round((time.perf_counter() - total_start) * 1000, 2)
            resp = format_response(
                query=query,
                route=route,
                qa=None,
                retrieved=None,
                reranked=None,
                timings=timings,
            )
            if not include_debug:
                resp.pop("debug", None)
            return resp

        if route.decision == "fail_closed":
            timings["retrieve_ms"] = 0.0
            timings["rerank_ms"] = 0.0
            timings["qa_ms"] = 0.0
            timings["total_ms"] = round((time.perf_counter() - total_start) * 1000, 2)
            msg = (
                "This policy topic is not available in the indexed knowledge "
                "corpus yet (fail-closed)."
            )
            resp = format_response(
                query=query,
                route=route,
                qa=None,
                retrieved=None,
                reranked=None,
                timings=timings,
                message=msg,
            )
            resp["answer"] = msg
            if not include_debug:
                resp.pop("debug", None)
            return resp

        t0 = time.perf_counter()
        top_n = self._effective_top_n(route.scopes)
        retrieved = self.retriever.retrieve(
            query,
            route.scopes,
            top_n=top_n,
        )
        timings["retrieve_ms"] = round((time.perf_counter() - t0) * 1000, 2)

        if not retrieved:
            timings["rerank_ms"] = 0.0
            timings["qa_ms"] = 0.0
            timings["total_ms"] = round((time.perf_counter() - total_start) * 1000, 2)
            resp = format_response(
                query=query,
                route=route,
                qa=None,
                retrieved=[],
                reranked=[],
                timings=timings,
                message=(
                    "No matching documents were found in the scoped policy corpus "
                    "for this question."
                ),
            )
            resp["ok"] = False
            resp["answer"] = resp["message"]
            if not include_debug:
                resp.pop("debug", None)
            return resp

        reranker = self._ensure_reranker()
        reranked, rerank_ms = reranker.rerank(
            query,
            retrieved,
            top_k=self.settings.rerank_top_k,
        )
        timings["rerank_ms"] = rerank_ms

        qa_engine = self._ensure_qa()
        qa = qa_engine.answer(query, reranked)
        timings["qa_ms"] = qa.latency_ms
        timings["total_ms"] = round((time.perf_counter() - total_start) * 1000, 2)

        resp = format_response(
            query=query,
            route=route,
            qa=qa,
            retrieved=retrieved,
            reranked=reranked,
            timings=timings,
        )
        resp.setdefault("routing", {})["pipeline"] = getattr(
            self.settings, "pipeline_mode", "default"
        ) or "default"
        if not include_debug:
            resp.pop("debug", None)
        return resp
