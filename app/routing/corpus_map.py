"""Corpus scope resolution from intent → SharePoint path filters."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class ScopeFilter:
    name: str
    path_prefixes: list[str] = field(default_factory=list)
    filename_contains: list[str] = field(default_factory=list)
    section_hints: list[str] = field(default_factory=list)

    def matches_path(self, path: str, filename: str = "") -> bool:
        path_n = (path or "").replace("\\", "/")
        filename_n = filename or Path(path_n).name
        prefix_ok = True
        if self.path_prefixes:
            prefix_ok = any(
                path_n.startswith(p) or f"/{p}" in f"/{path_n}"
                for p in self.path_prefixes
            )
        filename_ok = True
        if self.filename_contains:
            filename_ok = any(
                token.lower() in filename_n.lower() or token.lower() in path_n.lower()
                for token in self.filename_contains
            )
        return prefix_ok and filename_ok


class CorpusMap:
    def __init__(self, yaml_path: str | Path):
        with open(yaml_path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        self._scopes_raw: dict[str, dict] = data.get("scopes") or {}
        self._intent_scopes: dict[str, list[str]] = data.get("intent_scopes") or {}
        self._insurance_map: dict[str, str] = {
            k.lower(): v for k, v in (data.get("insurance_type_scope_map") or {}).items()
        }

    def get_scope(self, name: str) -> ScopeFilter | None:
        raw = self._scopes_raw.get(name)
        if not raw:
            return None
        return ScopeFilter(
            name=name,
            path_prefixes=list(raw.get("path_prefixes") or []),
            filename_contains=list(raw.get("filename_contains") or []),
            section_hints=list(raw.get("section_hints") or []),
        )

    def resolve_scopes(
        self,
        intent: str,
        entities: dict[str, Any] | None = None,
    ) -> list[ScopeFilter]:
        """Resolve intent → corpus scopes. Empty list = fail-closed."""
        entities = entities or {}
        scope_names = list(self._intent_scopes.get(intent, []))

        # Narrow insurance by insurance_type slot when present.
        if intent in {"insurance_policy", "claim_process"}:
            insurance_type = (
                entities.get("insurance_type")
                or entities.get("claim_type")
                or ""
            )
            if isinstance(insurance_type, str) and insurance_type.strip():
                key = insurance_type.strip().lower()
                mapped = self._insurance_map.get(key)
                if mapped is None:
                    for alias, scope_name in self._insurance_map.items():
                        if alias in key or key in alias:
                            mapped = scope_name
                            break
                if mapped:
                    scope_names = [mapped]

        scopes: list[ScopeFilter] = []
        for name in scope_names:
            scope = self.get_scope(name)
            if scope is not None:
                scopes.append(scope)
        return scopes
