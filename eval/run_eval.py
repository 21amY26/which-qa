"""Knowledge-path evaluation harness with citations and latency metrics.

Usage:
  python -m eval.run_eval
  python -m eval.run_eval --limit 5
  python scripts/eval_knowledge_path.py
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Ensure repo root is on sys.path when run as a script.
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from app.config import get_settings
from app.pipeline.knowledge_pipeline import KnowledgePipeline


def load_eval_set(path: Path) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                items.append(json.loads(line))
    return items


def _contains_any(text: str | None, needles: list[str] | None) -> bool:
    if not needles:
        return False
    hay = (text or "").lower()
    return any(n.lower() in hay for n in needles if n)


def _percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    if len(values) == 1:
        return round(values[0], 2)
    ordered = sorted(values)
    k = (len(ordered) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(ordered) - 1)
    if f == c:
        return round(ordered[f], 2)
    return round(ordered[f] + (ordered[c] - ordered[f]) * (k - f), 2)


def _latency_stats(values: list[float]) -> dict[str, float | None]:
    if not values:
        return {"mean": None, "p50": None, "p95": None, "n": 0}
    return {
        "mean": round(statistics.mean(values), 2),
        "p50": _percentile(values, 50),
        "p95": _percentile(values, 95),
        "n": len(values),
    }


def evaluate_item(item: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    routing = result.get("routing") or {}
    predicted_intent = routing.get("intent")
    predicted_domain = routing.get("domain")
    predicted_route = result.get("route")
    predicted_scopes = routing.get("corpus_scopes_used") or []

    checks: dict[str, bool | None] = {}
    failures: list[str] = []

    expected_intent = item.get("expected_intent")
    if expected_intent:
        ok = predicted_intent == expected_intent
        checks["intent_match"] = ok
        if not ok:
            failures.append(f"intent: expected={expected_intent} got={predicted_intent}")
    else:
        checks["intent_match"] = None

    expected_route = item.get("expected_route")
    if expected_route:
        expected_norm = expected_route.lower()
        ok = predicted_route == expected_norm
        checks["route_match"] = ok
        if not ok:
            failures.append(f"route: expected={expected_norm} got={predicted_route}")
    else:
        checks["route_match"] = None

    expected_scope = item.get("expected_scope")
    if expected_scope is not None:
        if expected_scope == []:
            ok = predicted_route == "fail_closed" or predicted_scopes == []
        else:
            ok = any(s in predicted_scopes for s in expected_scope) or set(
                expected_scope
            ) <= set(predicted_scopes)
        checks["scope_match"] = ok
        if not ok:
            failures.append(f"scope: expected={expected_scope} got={predicted_scopes}")
    else:
        checks["scope_match"] = None

    gold_kw = item.get("gold_keywords_in_context") or []
    debug = result.get("debug") or {}
    retrieved_texts = " ".join(
        c.get("chunk_text") or "" for c in (debug.get("retrieved") or [])
    )
    reranked_texts = " ".join(
        c.get("chunk_text") or "" for c in (debug.get("reranked") or [])
    )
    citation_texts = " ".join(
        (c.get("excerpt") or "") + " " + (c.get("document_title") or "")
        for c in (result.get("citations") or [])
    )
    context_blob = " ".join([retrieved_texts, reranked_texts, citation_texts])
    if gold_kw and predicted_route == "policy":
        hit = _contains_any(context_blob, gold_kw)
        checks["retrieval_keyword_hit"] = hit
        if not hit:
            failures.append(f"retrieval keywords missing: {gold_kw}")
    else:
        checks["retrieval_keyword_hit"] = None

    gold_ans = item.get("gold_answer_contains") or []
    answer = result.get("answer") or ""
    if gold_ans and predicted_route == "policy":
        hit = _contains_any(answer, gold_ans)
        checks["answer_keyword_hit"] = hit
        if not hit:
            failures.append(
                f"answer keywords missing: {gold_ans} | answer={answer[:120]!r}"
            )
    else:
        checks["answer_keyword_hit"] = None

    labeled = [v for v in checks.values() if v is not None]
    passed = all(labeled) if labeled else None

    return {
        "checks": checks,
        "passed": passed,
        "failures": failures,
        "predicted_intent": predicted_intent,
        "predicted_domain": predicted_domain,
        "predicted_route": predicted_route,
        "predicted_scopes": predicted_scopes,
    }


def aggregate_metrics(traces: list[dict[str, Any]]) -> dict[str, Any]:
    def rate(pairs: list[bool]) -> float | None:
        if not pairs:
            return None
        return round(sum(1 for x in pairs if x) / len(pairs), 4)

    intent_labeled = [
        t["eval"]["checks"]["intent_match"]
        for t in traces
        if t["eval"]["checks"]["intent_match"] is not None
    ]
    route_labeled = [
        t["eval"]["checks"]["route_match"]
        for t in traces
        if t["eval"]["checks"]["route_match"] is not None
    ]
    scope_labeled = [
        t["eval"]["checks"]["scope_match"]
        for t in traces
        if t["eval"]["checks"]["scope_match"] is not None
    ]
    retrieval_labeled = [
        t["eval"]["checks"]["retrieval_keyword_hit"]
        for t in traces
        if t["eval"]["checks"]["retrieval_keyword_hit"] is not None
    ]
    answer_labeled = [
        t["eval"]["checks"]["answer_keyword_hit"]
        for t in traces
        if t["eval"]["checks"]["answer_keyword_hit"] is not None
    ]
    overall = [t["eval"]["passed"] for t in traces if t["eval"]["passed"] is not None]

    latency_keys = ["classify_ms", "retrieve_ms", "rerank_ms", "qa_ms", "total_ms"]
    latency: dict[str, Any] = {}
    for key in latency_keys:
        vals = [
            float((t["result"].get("timings_ms") or {}).get(key) or 0.0)
            for t in traces
        ]
        latency[key] = _latency_stats(vals)

    by_category: dict[str, dict[str, Any]] = {}
    grouped: dict[str, list] = defaultdict(list)
    for t in traces:
        grouped[t["item"].get("category") or "unknown"].append(t)
    for cat, rows in grouped.items():
        cat_pass = [r["eval"]["passed"] for r in rows if r["eval"]["passed"] is not None]
        by_category[cat] = {
            "n": len(rows),
            "pass_rate": rate(cat_pass),
            "intent_accuracy": rate(
                [
                    r["eval"]["checks"]["intent_match"]
                    for r in rows
                    if r["eval"]["checks"]["intent_match"] is not None
                ]
            ),
            "route_accuracy": rate(
                [
                    r["eval"]["checks"]["route_match"]
                    for r in rows
                    if r["eval"]["checks"]["route_match"] is not None
                ]
            ),
        }

    failures = [
        {
            "id": t["item"].get("id"),
            "query": t["item"].get("query"),
            "category": t["item"].get("category"),
            "failures": t["eval"]["failures"],
            "predicted_intent": t["eval"]["predicted_intent"],
            "predicted_route": t["eval"]["predicted_route"],
            "answer": (t["result"].get("answer") or "")[:300],
            "citations": t["result"].get("citations") or [],
        }
        for t in traces
        if t["eval"]["passed"] is False
    ]

    return {
        "n_queries": len(traces),
        "overall_pass_rate": rate(overall),
        "intent_accuracy": rate(intent_labeled),
        "route_accuracy": rate(route_labeled),
        "scope_correctness": rate(scope_labeled),
        "retrieval_keyword_hit_rate": rate(retrieval_labeled),
        "qa_answer_keyword_hit_rate": rate(answer_labeled),
        "latency_ms": latency,
        "by_category": by_category,
        "n_failures": len(failures),
        "failures": failures,
    }


def write_report_md(
    path: Path,
    metrics: dict[str, Any],
    traces: list[dict[str, Any]],
    sample_n: int = 8,
) -> None:
    lines: list[str] = []
    lines.append("# Knowledge Path Eval Report")
    lines.append("")
    lines.append(f"Generated: {datetime.now(timezone.utc).isoformat()}")
    lines.append("")
    lines.append("## Summary metrics")
    lines.append("")
    lines.append(f"- Queries: **{metrics['n_queries']}**")
    lines.append(f"- Overall pass rate: **{metrics['overall_pass_rate']}**")
    lines.append(f"- Intent accuracy: **{metrics['intent_accuracy']}**")
    lines.append(f"- Route accuracy: **{metrics['route_accuracy']}**")
    lines.append(f"- Scope correctness: **{metrics['scope_correctness']}**")
    lines.append(
        f"- Retrieval keyword hit rate: **{metrics['retrieval_keyword_hit_rate']}**"
    )
    lines.append(
        f"- QA answer keyword hit rate: **{metrics['qa_answer_keyword_hit_rate']}**"
    )
    lines.append("")
    lines.append("### Latency (ms)")
    lines.append("")
    lines.append("| Stage | mean | p50 | p95 | n |")
    lines.append("|---|---:|---:|---:|---:|")
    for stage, stats in (metrics.get("latency_ms") or {}).items():
        lines.append(
            f"| {stage} | {stats.get('mean')} | {stats.get('p50')} | "
            f"{stats.get('p95')} | {stats.get('n')} |"
        )
    lines.append("")
    lines.append("### Per-category")
    lines.append("")
    for cat, row in (metrics.get("by_category") or {}).items():
        lines.append(
            f"- **{cat}**: n={row['n']}, pass={row['pass_rate']}, "
            f"intent={row['intent_accuracy']}, route={row['route_accuracy']}"
        )
    lines.append("")
    lines.append("## Sample Q → A + citations")
    lines.append("")
    policy_samples = [t for t in traces if t["result"].get("route") == "policy"][
        :sample_n
    ]
    for t in policy_samples:
        item = t["item"]
        res = t["result"]
        lines.append(f"### {item.get('id')}: {item.get('query')}")
        lines.append("")
        lines.append(
            f"- Intent: `{t['eval']['predicted_intent']}` "
            f"(conf={((res.get('routing') or {}).get('intent_confidence'))})"
        )
        lines.append(f"- Scopes: `{(res.get('routing') or {}).get('corpus_scopes_used')}`")
        lines.append(f"- Answer: {res.get('answer')}")
        lines.append(f"- Answer score: {res.get('answer_score')}")
        lines.append(f"- Timings: `{res.get('timings_ms')}`")
        lines.append("- Citations:")
        for c in res.get("citations") or []:
            lines.append(
                f"  - **{c.get('document_title')}** (`{c.get('source_path')}`) "
                f"rerank={c.get('rerank_score')} vector={c.get('vector_score')}"
            )
            excerpt = (c.get("excerpt") or "").replace("\n", " ")
            lines.append(f"    - excerpt: {excerpt[:200]}")
        lines.append("")

    if metrics.get("failures"):
        lines.append("## Failures")
        lines.append("")
        for f in metrics["failures"]:
            lines.append(f"- `{f['id']}` ({f['category']}): {f['query']}")
            for reason in f.get("failures") or []:
                lines.append(f"  - {reason}")
            lines.append(
                f"  - predicted: intent={f['predicted_intent']} route={f['predicted_route']}"
            )
            lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")


def write_csv(path: Path, traces: list[dict[str, Any]]) -> None:
    fields = [
        "id",
        "category",
        "query",
        "expected_intent",
        "predicted_intent",
        "expected_route",
        "predicted_route",
        "passed",
        "answer",
        "answer_score",
        "scopes",
        "classify_ms",
        "retrieve_ms",
        "rerank_ms",
        "qa_ms",
        "total_ms",
        "citation_titles",
    ]
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for t in traces:
            item = t["item"]
            res = t["result"]
            timings = res.get("timings_ms") or {}
            citations = res.get("citations") or []
            writer.writerow(
                {
                    "id": item.get("id"),
                    "category": item.get("category"),
                    "query": item.get("query"),
                    "expected_intent": item.get("expected_intent"),
                    "predicted_intent": t["eval"]["predicted_intent"],
                    "expected_route": item.get("expected_route"),
                    "predicted_route": t["eval"]["predicted_route"],
                    "passed": t["eval"]["passed"],
                    "answer": (res.get("answer") or "")[:500],
                    "answer_score": res.get("answer_score"),
                    "scopes": "|".join(t["eval"]["predicted_scopes"]),
                    "classify_ms": timings.get("classify_ms"),
                    "retrieve_ms": timings.get("retrieve_ms"),
                    "rerank_ms": timings.get("rerank_ms"),
                    "qa_ms": timings.get("qa_ms"),
                    "total_ms": timings.get("total_ms"),
                    "citation_titles": " | ".join(
                        c.get("document_title") or "" for c in citations
                    ),
                }
            )


def run_eval(
    eval_set_path: Path,
    output_dir: Path,
    limit: int | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    settings.use_local_retriever = True

    print(
        "Loading knowledge pipeline "
        "(intent + fixture retriever; reranker/QA on first policy query)..."
    )
    from app.knowledge.retrieve import LocalFixtureRetriever

    fixture_retriever = LocalFixtureRetriever(
        fixture_path=settings.fixture_corpus_path,
        embedding_model_id=settings.embedding_model_id,
        device=settings.device,
    )
    pipeline = KnowledgePipeline(settings, retriever=fixture_retriever)

    items = load_eval_set(eval_set_path)
    if limit is not None:
        items = items[:limit]

    output_dir.mkdir(parents=True, exist_ok=True)
    traces: list[dict[str, Any]] = []
    per_query_path = output_dir / "per_query.jsonl"

    with open(per_query_path, "w", encoding="utf-8") as out_f:
        for i, item in enumerate(items, start=1):
            query = item["query"]
            print(f"[{i}/{len(items)}] {item.get('id')}: {query[:70]}")
            result = pipeline.ask(
                query,
                entities=item.get("entities"),
                include_debug=True,
            )
            evaluation = evaluate_item(item, result)
            trace = {
                "item": item,
                "result": result,
                "eval": evaluation,
            }
            traces.append(trace)
            out_f.write(json.dumps(trace, ensure_ascii=False) + "\n")
            status = (
                "PASS"
                if evaluation["passed"] is True
                else ("FAIL" if evaluation["passed"] is False else "N/A")
            )
            print(
                f"    -> {status} intent={evaluation['predicted_intent']} "
                f"route={evaluation['predicted_route']} "
                f"total_ms={(result.get('timings_ms') or {}).get('total_ms')}"
            )

    metrics = aggregate_metrics(traces)
    metrics["generated_at"] = datetime.now(timezone.utc).isoformat()
    metrics["eval_set"] = str(eval_set_path)
    metrics["retriever"] = "local_fixture"
    metrics["intent_model"] = str(settings.intent_model_dir)
    metrics["reranker"] = settings.reranker_model_id
    metrics["qa_model"] = settings.qa_model_id

    (output_dir / "metrics_summary.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
    (output_dir / "results.json").write_text(
        json.dumps(
            {
                "metrics": metrics,
                "n_traces": len(traces),
                "sample_answers": [
                    {
                        "id": t["item"].get("id"),
                        "query": t["item"].get("query"),
                        "answer": t["result"].get("answer"),
                        "citations": t["result"].get("citations"),
                        "routing": t["result"].get("routing"),
                        "timings_ms": t["result"].get("timings_ms"),
                        "passed": t["eval"]["passed"],
                    }
                    for t in traces
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    write_report_md(output_dir / "report.md", metrics, traces)
    write_csv(output_dir / "per_query.csv", traces)

    print("\n=== Metrics summary ===")
    print(
        json.dumps(
            {
                k: metrics[k]
                for k in [
                    "n_queries",
                    "overall_pass_rate",
                    "intent_accuracy",
                    "route_accuracy",
                    "scope_correctness",
                    "retrieval_keyword_hit_rate",
                    "qa_answer_keyword_hit_rate",
                    "n_failures",
                ]
            },
            indent=2,
        )
    )
    print(f"\nWrote outputs to {output_dir}")
    return metrics


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run knowledge-path QA evaluation")
    parser.add_argument(
        "--eval-set",
        type=Path,
        default=_REPO_ROOT / "eval" / "knowledge_eval_set.jsonl",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=_REPO_ROOT / "model_results" / "knowledge_path_eval",
    )
    parser.add_argument("--limit", type=int, default=None, help="Run only first N queries")
    args = parser.parse_args(argv)
    run_eval(args.eval_set, args.output_dir, limit=args.limit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
