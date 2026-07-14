"""Evaluate the length-capped knowledge pipeline (same query set + length-limit cases).

Writes a parallel report set under `eval_results_length_capped/`:
  knowledge_pipeline_results.json
  knowledge_pipeline_report.md
  README.md

Usage:
  python scripts/evaluate_length_capped_pipeline.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from app.config import get_settings  # noqa: E402
from app.pipeline.length_capped_pipeline import LengthCappedKnowledgePipeline  # noqa: E402

OUTPUT_DIR = REPO_ROOT / "eval_results_length_capped"


def _load_default_eval_module() -> Any:
    path = REPO_ROOT / "scripts" / "evaluate_knowledge_pipeline.py"
    spec = importlib.util.spec_from_file_location("evaluate_knowledge_pipeline", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


LENGTH_PROBES: list[dict[str, Any]] = [
    {
        "id": "len-01",
        "category": "Length limit: oversize query (should reject)",
        "query": (
            "Please explain "
            + ("maternity leave entitlements and related HR clauses " * 40)
        ),
        "entities": None,
        "expected_route": "reject",
        "expected_scopes": None,
        "note": "Intentionally longer than MAX_QUERY_CHARS; length-capped pipeline must reject.",
        "expect_length_reject": True,
    },
    {
        "id": "len-02",
        "category": "Length limit: short query still answers",
        "query": "How many weeks of maternity leave?",
        "entities": None,
        "expected_route": "policy",
        "expected_scopes": ["hr_handbook"],
        "note": "Control case — same topic as hr-01, must still succeed under caps.",
    },
]


def build_markdown_report(records: list[dict[str, Any]], summary: dict[str, Any]) -> str:
    lines = [
        "# Length-Capped Knowledge Pipeline — Evaluation Report",
        "",
        (
            "Same end-to-end knowledge path as the default pipeline, with hard "
            "**max input / max output** budgets:"
        ),
        "",
        "- Reject queries longer than `MAX_QUERY_CHARS` (default 500)",
        "- Per-chunk extractive QA within `MAX_SEQ_LEN` (default 384) and "
        "`MAX_ANSWER_LEN` tokens (default 64)",
        "- Final answer hard-capped to `MAX_ANSWER_CHARS_CAPPED` (default 300)",
        "",
        (
            "**Backend:** `local` synthetic corpus — see "
            "`eval_results_length_capped/README.md` for the real-data caveat."
        ),
        "",
        "## Aggregate summary",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Total queries | {summary['total']} |",
        (
            f"| Routing pass rate | {summary['pass_rate']:.1%} "
            f"({summary['n_pass']}/{summary['total']}) |"
        ),
        (
            f"| Correctly gated off (non-Policy) | "
            f"{summary['n_reject_expected_and_correct']}/{summary['n_reject_expected']} |"
        ),
        (
            f"| Correctly fail-closed (no corpus) | "
            f"{summary['n_fail_closed_expected_and_correct']}/"
            f"{summary['n_fail_closed_expected']} |"
        ),
        (
            f"| Correctly routed to policy+scope | "
            f"{summary['n_policy_expected_and_correct']}/{summary['n_policy_expected']} |"
        ),
        f"| Avg total latency (ms) | {summary['avg_total_latency_ms']:.1f} |",
        f"| Avg classify latency (ms) | {summary['avg_classify_ms']:.1f} |",
        f"| Avg retrieve latency (ms) | {summary['avg_retrieve_ms']:.1f} |",
        f"| Avg rerank latency (ms) | {summary['avg_rerank_ms']:.1f} |",
        f"| Avg QA latency (ms) | {summary['avg_qa_ms']:.1f} |",
        (
            f"| Avg vector score (top-1, policy queries) | "
            f"{summary['avg_top1_vector_score']:.4f} |"
        ),
        (
            f"| Avg rerank score (top-1, policy queries) | "
            f"{summary['avg_top1_rerank_score']:.4f} |"
        ),
        f"| Avg QA answer score (policy queries) | {summary['avg_qa_score']:.4f} |",
        "",
        "## Per-query results",
        "",
    ]

    for r in records:
        status = "PASS" if r["overall_pass"] else "FAIL"
        lines.append(f"### `{r['id']}` [{status}] — {r['category']}")
        lines.append("")
        q = r["query"]
        lines.append(f"**Query:** {q[:300]}{'…' if len(q) > 300 else ''}")
        lines.append(f"**Query chars:** {len(q)}")
        if r.get("entities"):
            lines.append(f"**Entities:** `{r['entities']}`")
        if r.get("note"):
            lines.append(f"**Note:** {r['note']}")
        lines.append("")
        lines.append(
            f"- Detected: domain=`{r['domain']}` ({r['domain_confidence']}), "
            f"intent=`{r['intent']}` ({r['intent_confidence']}), "
            f"policy_gate_source=`{r['policy_gate_source']}`"
        )
        lines.append(
            f"- Expected route=`{r['expected_route']}` / scopes=`{r['expected_scopes']}` "
            f"→ Actual route=`{r['actual_route']}` / scopes=`{r['actual_scopes']}` "
            f"(route_pass={r['route_pass']}, scope_pass={r['scope_pass']})"
        )
        if r.get("reason"):
            lines.append(f"- Reason: {r['reason']}")
        if r.get("answer"):
            ans = r["answer"]
            lines.append(
                f"- **Answer** ({len(ans)} chars, score={r['answer_score']}): {ans}"
            )
        if r.get("citations"):
            cit_str = "; ".join(
                f"{c['document_title']} [{c['chunk_id']}]" for c in r["citations"]
            )
            lines.append(f"- Citations: {cit_str}")
        t = r.get("timings_ms") or {}
        lines.append(
            f"- Latency (ms): classify={t.get('classify_ms')}, "
            f"retrieve={t.get('retrieve_ms')}, rerank={t.get('rerank_ms')}, "
            f"qa={t.get('qa_ms')}, total={t.get('total_ms')}"
        )
        lines.append("")

    return "\n".join(lines)


def write_readme(summary: dict[str, Any], settings: Any) -> str:
    return f"""# Length-capped pipeline evaluation results

Parallel evaluation of the **length-capped** knowledge path
(`LengthCappedKnowledgePipeline`).

## Limits under test

| Knob | Value |
|------|-------|
| `MAX_QUERY_CHARS` (input) | {settings.max_query_chars} |
| `MAX_SEQ_LEN` (QA model input) | {settings.max_seq_len} |
| `MAX_ANSWER_LEN` (span tokens) | {settings.max_answer_len} |
| `MAX_ANSWER_CHARS_CAPPED` (output string) | {settings.max_answer_chars_capped} |

## Trust caveat

Same as `eval_results/`: routing/latency are real; answer text comes from the
**synthetic** `data/policies/` corpus unless you switch to real PDFs or Postgres.

## Aggregate

- Routing pass rate: **{summary['pass_rate']:.1%}** ({summary['n_pass']}/{summary['total']})
- Avg total latency: **{summary['avg_total_latency_ms']:.1f} ms**

## Files

- `knowledge_pipeline_report.md` — human-readable per-query report
- `knowledge_pipeline_results.json` — full structured records

## Re-run

```bash
python scripts/evaluate_length_capped_pipeline.py
```

Interactive CLI:

```bash
python scripts/ask_cli.py --pipeline length_capped
```
"""


def main() -> None:
    eval_mod = _load_default_eval_module()
    TEST_QUERIES = eval_mod.TEST_QUERIES
    run_query = eval_mod.run_query
    compute_summary = eval_mod.compute_summary

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    settings = get_settings()
    print(
        f"Length-capped eval — MAX_QUERY_CHARS={settings.max_query_chars} "
        f"MAX_SEQ_LEN={settings.max_seq_len} MAX_ANSWER_LEN={settings.max_answer_len} "
        f"MAX_ANSWER_CHARS_CAPPED={settings.max_answer_chars_capped}"
    )
    print(f"RETRIEVAL_BACKEND={settings.retrieval_backend}")

    print("Loading length-capped pipeline...")
    t0 = time.perf_counter()
    pipeline = LengthCappedKnowledgePipeline(settings)
    pipeline._ensure_reranker()
    pipeline._ensure_qa()
    ensure_model = getattr(pipeline.retriever, "_ensure_model", None)
    if callable(ensure_model):
        ensure_model()
    print(f"Pipeline ready in {time.perf_counter() - t0:.1f}s")

    cases = list(TEST_QUERIES) + LENGTH_PROBES
    records: list[dict[str, Any]] = []
    for case in cases:
        preview = case["query"][:70].replace("\n", " ")
        print(f"Running {case['id']}: {preview!r}")
        record = run_query(pipeline, case)

        if case.get("expect_length_reject"):
            reason = (record.get("reason") or record.get("message") or "").lower()
            length_ok = record["actual_route"] == "reject" and (
                "max input length" in reason or "exceeds max" in reason
            )
            record["route_pass"] = length_ok
            record["overall_pass"] = length_ok
            record["length_reject_ok"] = length_ok

        # Enforce output char cap reporting for policy answers
        ans = record.get("answer") or ""
        record["answer_within_cap"] = (
            len(ans) <= settings.max_answer_chars_capped + 1  # allow ellipsis
        )

        records.append(record)
        status = "PASS" if record["overall_pass"] else "FAIL"
        print(
            f"  -> {status}  route={record['actual_route']} "
            f"scopes={record['actual_scopes']}  ans_chars={len(ans)}"
        )

    summary = compute_summary(records)
    summary["pipeline"] = "length_capped"
    summary["limits"] = {
        "max_query_chars": settings.max_query_chars,
        "max_seq_len": settings.max_seq_len,
        "max_answer_len": settings.max_answer_len,
        "max_answer_chars_capped": settings.max_answer_chars_capped,
    }

    results_path = OUTPUT_DIR / "knowledge_pipeline_results.json"
    with open(results_path, "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "records": records}, f, indent=2)
    print(f"\nWrote {results_path}")

    report_path = OUTPUT_DIR / "knowledge_pipeline_report.md"
    report_path.write_text(build_markdown_report(records, summary), encoding="utf-8")
    print(f"Wrote {report_path}")

    readme_path = OUTPUT_DIR / "README.md"
    readme_path.write_text(write_readme(summary, settings), encoding="utf-8")
    print(f"Wrote {readme_path}")

    print("\n=== Summary ===")
    print(
        f"Routing pass rate: {summary['pass_rate']:.1%} "
        f"({summary['n_pass']}/{summary['total']})"
    )
    print(f"Avg total latency: {summary['avg_total_latency_ms']:.1f} ms")


if __name__ == "__main__":
    main()
