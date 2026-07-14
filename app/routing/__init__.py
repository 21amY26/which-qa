"""Routing package — Policy gate and corpus scope map."""

from app.routing.corpus_map import CorpusMap, ScopeFilter
from app.routing.intent_metadata import INTENT_METADATA, is_policy_intent
from app.routing.router import PolicyRouter, RouteResult

__all__ = [
    "CorpusMap",
    "ScopeFilter",
    "INTENT_METADATA",
    "is_policy_intent",
    "PolicyRouter",
    "RouteResult",
]
