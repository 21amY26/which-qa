"""Policy-only router: intent gate + corpus scope resolution."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from app.routing.corpus_map import CorpusMap, ScopeFilter
from app.routing.intent_metadata import INTENT_METADATA, is_policy_intent

RouteDecision = Literal["policy", "reject", "fail_closed"]


@dataclass
class RouteResult:
    decision: RouteDecision
    intent: str
    domain: str
    intent_confidence: float
    domain_confidence: float
    source: str | None
    response_type: str | None
    scopes: list[ScopeFilter] = field(default_factory=list)
    reason: str = ""
    top_intents: list[dict[str, Any]] = field(default_factory=list)


class PolicyRouter:
    def __init__(self, corpus_map: CorpusMap, confidence_floor: float = 0.25):
        self.corpus_map = corpus_map
        self.confidence_floor = confidence_floor

    def route(
        self,
        classification: dict[str, Any],
        entities: dict[str, Any] | None = None,
    ) -> RouteResult:
        intent = classification.get("intent") or ""
        domain = classification.get("domain") or ""
        intent_conf = float(classification.get("intent_confidence") or 0.0)
        domain_conf = float(classification.get("domain_confidence") or 0.0)
        top_intents = classification.get("top_intents") or []
        meta = INTENT_METADATA.get(intent)

        base = RouteResult(
            decision="reject",
            intent=intent,
            domain=domain,
            intent_confidence=intent_conf,
            domain_confidence=domain_conf,
            source=(meta or {}).get("source"),
            response_type=(meta or {}).get("response_type"),
            top_intents=top_intents,
        )

        if intent_conf < self.confidence_floor:
            base.reason = (
                f"Intent confidence {intent_conf:.3f} below floor "
                f"{self.confidence_floor:.3f}"
            )
            return base

        if not is_policy_intent(intent):
            source = (meta or {}).get("source", "unknown")
            base.reason = (
                f"Intent '{intent}' is not a Policy/extractive_qa route "
                f"(source={source}). Not handled by knowledge path."
            )
            return base

        scopes = self.corpus_map.resolve_scopes(intent, entities)
        if not scopes:
            base.decision = "fail_closed"
            base.reason = (
                f"Policy intent '{intent}' has no indexed corpus scopes "
                "(fail-closed)."
            )
            return base

        base.decision = "policy"
        base.scopes = scopes
        base.reason = "Policy intent with resolved corpus scopes"
        return base
