"""FastAPI entrypoint for the knowledge path."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.config import get_settings
from app.pipeline.length_capped_pipeline import build_pipeline

app = FastAPI(
    title="Knowledge Path QA",
    description=(
        "Policy-route hybrid QA: MiniLM intent gate → corpus scope → "
        "retrieve → cross-encoder rerank → extractive QA (no generative LLM). "
        "Supports PIPELINE_MODE=default (concat context) or length_capped "
        "(per-chunk QA with hard query/answer limits)."
    ),
    version="0.1.0",
)


class AskRequest(BaseModel):
    query: str = Field(..., min_length=1, description="User question")
    entities: dict[str, Any] | None = Field(
        default=None,
        description="Optional slots (e.g. insurance_type) for scope narrowing",
    )
    include_debug: bool = Field(
        default=False,
        description="Include retrieved/reranked chunk traces",
    )


class AskResponse(BaseModel):
    ok: bool
    route: str
    message: str | None = None
    answer: str | None = None
    answer_score: float | None = None
    citations: list[dict[str, Any]] = Field(default_factory=list)
    sources: list[dict[str, Any]] = Field(default_factory=list)
    routing: dict[str, Any] = Field(default_factory=dict)
    timings_ms: dict[str, float] = Field(default_factory=dict)
    debug: dict[str, Any] | None = None
    query: str | None = None


@lru_cache(maxsize=1)
def get_pipeline():
    settings = get_settings()
    return build_pipeline(settings.pipeline_mode, settings=settings)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/knowledge/ask", response_model=AskResponse)
def knowledge_ask(body: AskRequest) -> dict[str, Any]:
    if not body.query.strip():
        raise HTTPException(status_code=400, detail="query must not be empty")
    pipeline = get_pipeline()
    return pipeline.ask(
        body.query.strip(),
        entities=body.entities,
        include_debug=body.include_debug,
    )


def main() -> None:
    import uvicorn

    uvicorn.run("app.api.main:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    main()
