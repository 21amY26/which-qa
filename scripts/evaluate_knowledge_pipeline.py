"""End-to-end evaluation of the knowledge (Policy/RAG) pipeline against varied queries.

Runs a hand-labeled set of natural-language queries — spanning HR, IT/ISMS, Finance
insurance, and adversarial/out-of-scope cases — through the full
`classify -> policy gate -> corpus scope -> retrieve -> rerank -> QA -> format` pipeline
using the LOCAL backend + SYNTHETIC placeholder corpus under `data/policies/`.

IMPORTANT: this exercises pipeline *mechanics* (routing correctness, latency, citation
plumbing) — not real-world answer quality, since the corpus is synthetic. See
`eval_results/README.md` for the full caveat and how to point this at real data.

Outputs:
  eval_results/knowledge_pipeline_results.json  — full structured per-query records
  eval_results/knowledge_pipeline_report.md     — human-readable report + summary table

Usage:
  python scripts/evaluate_knowledge_pipeline.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from app.config import get_settings  # noqa: E402
from app.pipeline.knowledge_pipeline import KnowledgePipeline  # noqa: E402

OUTPUT_DIR = REPO_ROOT / "eval_results"

# ── Hand-labeled test set ────────────────────────────────────────────────────────
# expected_route: "policy" | "reject" | "fail_closed"
# expected_scopes: list of corpus_scopes.yaml scope names the query should resolve to,
#                  or None when expected_route != "policy".
TEST_QUERIES: list[dict[str, Any]] = [
    # ── HR: leave / handbook ──────────────────────────────────────────────
    {
        "id": "hr-01",
        "category": "HR leave",
        "query": "How many weeks of maternity leave am I entitled to?",
        "entities": None,
        "expected_route": "policy",
        "expected_scopes": ["hr_handbook"],
        "note": "Should route to hr_handbook and extract '26 weeks'.",
    },
    {
        "id": "hr-02",
        "category": "HR leave",
        "query": "What is the minimum notice period required if I resign?",
        "entities": None,
        "expected_route": "policy",
        "expected_scopes": ["hr_handbook"],
        "note": "Should route to hr_handbook (offboarding section).",
    },
    {
        "id": "hr-03",
        "category": "HR leave",
        "query": "How many days of privilege leave do I accrue every year?",
        "entities": None,
        "expected_route": "policy",
        "expected_scopes": ["hr_handbook"],
    },
    {
        "id": "hr-04",
        "category": "HR handbook",
        "query": "What happens on day one of new employee onboarding?",
        "entities": None,
        "expected_route": "policy",
        "expected_scopes": ["hr_handbook"],
    },
    {
        "id": "hr-05",
        "category": "HR handbook",
        "query": "How long is the probation period for new hires before confirmation?",
        "entities": None,
        "expected_route": "policy",
        "expected_scopes": ["hr_handbook"],
    },
    {
        "id": "hr-06",
        "category": "HR travel",
        "query": "What is the per diem allowance for domestic business travel?",
        "entities": None,
        "expected_route": "policy",
        "expected_scopes": ["hr_handbook"],
        "note": "travel_policy intent -> hr_handbook per corpus_scopes.yaml.",
    },
    # ── IT / ISMS security ─────────────────────────────────────────────────
    {
        "id": "it-01",
        "category": "IT/ISMS security",
        "query": "What is the minimum password length required by the security policy?",
        "entities": None,
        "expected_route": "policy",
        "expected_scopes": ["it_isms"],
    },
    {
        "id": "it-02",
        "category": "IT/ISMS security",
        "query": "How often must employees complete information security awareness training?",
        "entities": None,
        "expected_route": "policy",
        "expected_scopes": ["it_isms"],
    },
    {
        "id": "it-03",
        "category": "IT/ISMS security",
        "query": "How is company data classified under the information security standard?",
        "entities": None,
        "expected_route": "policy",
        "expected_scopes": ["it_isms"],
    },
    {
        "id": "it-04",
        "category": "IT/ISMS security",
        "query": "What should I do immediately if I lose my company laptop?",
        "entities": None,
        "expected_route": "policy",
        "expected_scopes": ["it_isms"],
    },
    # ── Finance insurance (accident / mediclaim / GTL) ────────────────────
    {
        "id": "fin-01",
        "category": "Finance insurance (accident)",
        "query": "What is the sum insured under the Group Personal Accident policy?",
        "entities": {"insurance_type": "accident"},
        "expected_route": "policy",
        "expected_scopes": ["finance_accident"],
        "note": "insurance_type slot should narrow finance_health_all -> finance_accident.",
    },
    {
        "id": "fin-02",
        "category": "Finance insurance (mediclaim)",
        "query": "How do I get pre-authorization for a cashless hospitalization claim?",
        "entities": {"insurance_type": "mediclaim"},
        "expected_route": "policy",
        "expected_scopes": ["finance_mediclaim"],
    },
    {
        "id": "fin-03",
        "category": "Finance insurance (GTL)",
        "query": "What is the life insurance cover amount under the Group Term Life policy?",
        "entities": {"insurance_type": "GTL"},
        "expected_route": "policy",
        "expected_scopes": ["finance_gtl"],
    },
    {
        "id": "fin-04",
        "category": "Finance insurance (general)",
        "query": "What health insurance coverage is provided to employees and their families?",
        "entities": None,
        "expected_route": "policy",
        "expected_scopes": ["finance_health_all"],
        "note": "No insurance_type slot -> stays at broad finance_health_all scope.",
    },
    {
        "id": "fin-05",
        "category": "Finance claim process",
        "query": "How many days do I have to submit a reimbursement claim after hospital discharge?",
        "entities": None,
        "expected_route": "policy",
        "expected_scopes": ["finance_health_all"],
        "note": "claim_process intent -> finance_health_all.",
    },
    # ── Adversarial / out-of-scope ─────────────────────────────────────────
    {
        "id": "adv-01",
        "category": "Adversarial: API-style (should be gated off)",
        "query": "What is my current leave balance for this year?",
        "entities": None,
        "expected_route": "reject",
        "expected_scopes": None,
        "note": "leave_balance is source=API -> not handled by the knowledge/Policy route.",
    },
    {
        "id": "adv-02",
        "category": "Adversarial: fail-closed (no corpus)",
        "query": "What is the process for claiming reimbursement of travel expenses?",
        "entities": None,
        "expected_route": "fail_closed",
        "expected_scopes": None,
        "note": "reimbursement_policy is Policy but intent_scopes maps to [] -> fail-closed.",
    },
    {
        "id": "adv-03",
        "category": "Adversarial: fail-closed (no corpus)",
        "query": "What is the project policy for changing a project's assigned manager?",
        "entities": None,
        "expected_route": "fail_closed",
        "expected_scopes": None,
        "note": "project_policy is Policy but PMO has no indexed corpus -> fail-closed.",
    },
    {
        "id": "adv-04",
        "category": "Adversarial: non-policy chit-chat (should be gated off)",
        "query": "Thanks a lot, that's all I needed for now!",
        "entities": None,
        "expected_route": "reject",
        "expected_scopes": None,
        "note": "thanks is source=Hybrid -> not handled by the knowledge/Policy route.",
    },
    {
        "id": "adv-05",
        "category": "Adversarial: in-scope route, no good matching content",
        "query": "What is the company's dress code policy for the office?",
        "entities": None,
        "expected_route": "policy",
        "expected_scopes": ["hr_handbook"],
        "note": (
            "handbook_query -> hr_handbook resolves and retrieval runs, but the synthetic "
            "corpus has no dress-code content, so this exercises the low-QA-confidence "
            "'could not extract a confident answer' path rather than a real answer."
        ),
        "expect_low_confidence_answer": True,
    },
]


def run_query(pipeline: KnowledgePipeline, case: dict[str, Any]) -> dict[str, Any]:
    result = pipeline.ask(case["query"], entities=case.get("entities"), include_debug=True)

    routing = result.get("routing", {})
    debug = result.get("debug", {}) or {}
    retrieved = debug.get("retrieved", [])
    reranked = debug.get("reranked", [])

    actual_route = result.get("route")
    actual_scopes = routing.get("corpus_scopes_used", [])

    scope_pass = True
    if case["expected_scopes"] is not None:
        scope_pass = sorted(actual_scopes) == sorted(case["expected_scopes"])
    route_pass = actual_route == case["expected_route"]
    overall_pass = route_pass and scope_pass

    qa_withheld = False
    if reranked or retrieved:
        # confidentiality withholding surfaces as a specific formatter message
        qa_withheld = "confidentiality rules" in (result.get("answer") or "")

    record = {
        "id": case["id"],
        "category": case["category"],
        "query": case["query"],
        "entities": case.get("entities"),
        "note": case.get("note", ""),
        "expected_route": case["expected_route"],
        "expected_scopes": case["expected_scopes"],
        "actual_route": actual_route,
        "actual_scopes": actual_scopes,
        "route_pass": route_pass,
        "scope_pass": scope_pass,
        "overall_pass": overall_pass,
        "domain": routing.get("domain"),
        "intent": routing.get("intent"),
        "domain_confidence": routing.get("domain_confidence"),
        "intent_confidence": routing.get("intent_confidence"),
        "policy_gate_source": routing.get("source"),
        "reason": routing.get("reason") or result.get("message"),
        "message": result.get("message"),
        "answer_chars": len(result.get("answer") or ""),
        "pipeline": routing.get("pipeline", "default"),
        "top_retrieved": [
            {
                "chunk_id": c["chunk_id"],
                "document_title": c["document_title"],
                "vector_rank": c["vector_rank"],
                "vector_score": c["vector_score"],
            }
            for c in retrieved[:10]
        ],
        "reranked": [
            {
                "chunk_id": c["chunk_id"],
                "document_title": c["document_title"],
                "vector_rank": c["vector_rank"],
                "rerank_rank": c["rerank_rank"],
                "rerank_score": c["rerank_score"],
            }
            for c in reranked
        ],
        "answer": result.get("answer"),
        "answer_score": result.get("answer_score"),
        "qa_source_chunk_id": routing.get("qa_source_chunk_id"),
        "confidentiality_withheld": qa_withheld,
        "citations": result.get("citations", []),
        "timings_ms": result.get("timings_ms", {}),
    }
    return record


def build_markdown_report(records: list[dict[str, Any]], summary: dict[str, Any]) -> str:
    lines = []
    lines.append("# Knowledge Pipeline — End-to-End Evaluation Report")
    lines.append("")
    lines.append(
        "**Backend:** `local` (self-contained `data/policies/` synthetic corpus — see "
        "`eval_results/README.md` for the real-data caveat). Every query below ran "
        "through the full `classify -> policy gate -> corpus scope -> retrieve -> "
        "rerank -> extractive QA -> format` pipeline."
    )
    lines.append("")
    lines.append("## Aggregate summary")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("|---|---|")
    lines.append(f"| Total queries | {summary['total']} |")
    lines.append(f"| Routing pass rate | {summary['pass_rate']:.1%} ({summary['n_pass']}/{summary['total']}) |")
    lines.append(f"| Correctly gated off (non-Policy) | {summary['n_reject_expected_and_correct']}/{summary['n_reject_expected']} |")
    lines.append(f"| Correctly fail-closed (no corpus) | {summary['n_fail_closed_expected_and_correct']}/{summary['n_fail_closed_expected']} |")
    lines.append(f"| Correctly routed to policy+scope | {summary['n_policy_expected_and_correct']}/{summary['n_policy_expected']} |")
    lines.append(f"| Avg total latency (ms) | {summary['avg_total_latency_ms']:.1f} |")
    lines.append(f"| Avg classify latency (ms) | {summary['avg_classify_ms']:.1f} |")
    lines.append(f"| Avg retrieve latency (ms) | {summary['avg_retrieve_ms']:.1f} |")
    lines.append(f"| Avg rerank latency (ms) | {summary['avg_rerank_ms']:.1f} |")
    lines.append(f"| Avg QA latency (ms) | {summary['avg_qa_ms']:.1f} |")
    lines.append(f"| Avg vector score (top-1, policy queries) | {summary['avg_top1_vector_score']:.4f} |")
    lines.append(f"| Avg rerank score (top-1, policy queries) | {summary['avg_top1_rerank_score']:.4f} |")
    lines.append(f"| Avg QA answer score (policy queries) | {summary['avg_qa_score']:.4f} |")
    lines.append("")

    lines.append("## Per-query results")
    lines.append("")
    for r in records:
        status = "PASS" if r["overall_pass"] else "FAIL"
        lines.append(f"### `{r['id']}` [{status}] — {r['category']}")
        lines.append("")
        lines.append(f"**Query:** {r['query']}")
        if r["entities"]:
            lines.append(f"**Entities:** `{r['entities']}`")
        if r["note"]:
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
        if r["reason"]:
            lines.append(f"- Reason: {r['reason']}")
        if r["top_retrieved"]:
            top_str = ", ".join(
                f"{c['chunk_id']}(v={c['vector_score']})" for c in r["top_retrieved"][:5]
            )
            lines.append(f"- Top retrieved (vector): {top_str}")
        if r["reranked"]:
            rr_str = ", ".join(
                f"{c['chunk_id']}(rr={c['rerank_score']})" for c in r["reranked"]
            )
            lines.append(f"- Reranked order: {rr_str}")
        if r["answer"]:
            lines.append(f"- **Answer:** {r['answer']}  (score={r['answer_score']})")
        if r["confidentiality_withheld"]:
            lines.append("- ⚠️ Confidentiality filter triggered — answer withheld.")
        if r["citations"]:
            cit_str = "; ".join(
                f"{c['document_title']} [{c['chunk_id']}] (vec={c['vector_score']}, rr={c['rerank_score']})"
                for c in r["citations"]
            )
            lines.append(f"- Citations: {cit_str}")
        t = r["timings_ms"]
        lines.append(
            f"- Latency (ms): classify={t.get('classify_ms')}, retrieve={t.get('retrieve_ms')}, "
            f"rerank={t.get('rerank_ms')}, qa={t.get('qa_ms')}, total={t.get('total_ms')}"
        )
        lines.append("")

    return "\n".join(lines)


def compute_summary(records: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(records)
    n_pass = sum(1 for r in records if r["overall_pass"])

    reject_expected = [r for r in records if r["expected_route"] == "reject"]
    fail_closed_expected = [r for r in records if r["expected_route"] == "fail_closed"]
    policy_expected = [r for r in records if r["expected_route"] == "policy"]

    def latencies(key: str) -> list[float]:
        return [r["timings_ms"].get(key, 0.0) or 0.0 for r in records]

    policy_records_with_answer = [r for r in policy_expected if r["answer_score"] is not None]
    top1_vector = [
        r["top_retrieved"][0]["vector_score"]
        for r in policy_expected
        if r["top_retrieved"]
    ]
    top1_rerank = [
        r["reranked"][0]["rerank_score"]
        for r in policy_expected
        if r["reranked"]
    ]

    def avg(vals: list[float]) -> float:
        return sum(vals) / len(vals) if vals else 0.0

    return {
        "total": total,
        "n_pass": n_pass,
        "pass_rate": n_pass / total if total else 0.0,
        "n_reject_expected": len(reject_expected),
        "n_reject_expected_and_correct": sum(1 for r in reject_expected if r["overall_pass"]),
        "n_fail_closed_expected": len(fail_closed_expected),
        "n_fail_closed_expected_and_correct": sum(1 for r in fail_closed_expected if r["overall_pass"]),
        "n_policy_expected": len(policy_expected),
        "n_policy_expected_and_correct": sum(1 for r in policy_expected if r["overall_pass"]),
        "avg_total_latency_ms": avg(latencies("total_ms")),
        "avg_classify_ms": avg(latencies("classify_ms")),
        "avg_retrieve_ms": avg(latencies("retrieve_ms")),
        "avg_rerank_ms": avg(latencies("rerank_ms")),
        "avg_qa_ms": avg(latencies("qa_ms")),
        "avg_top1_vector_score": avg(top1_vector),
        "avg_top1_rerank_score": avg(top1_rerank),
        "avg_qa_score": avg([r["answer_score"] for r in policy_records_with_answer]),
    }


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    settings = get_settings()
    print(f"RETRIEVAL_BACKEND={settings.retrieval_backend}  policies_dir={settings.policies_dir}")

    print("Loading pipeline (intent classifier + local index + reranker + QA model) ...")
    t0 = time.perf_counter()
    pipeline = KnowledgePipeline(settings)
    # Warm up reranker + QA lazily-loaded models now so per-query latency is representative.
    pipeline._ensure_reranker()
    pipeline._ensure_qa()
    # The local retriever's embedding model also lazy-loads on first use; warm it up
    # directly so the first real test-case timing isn't skewed by one-time model-load
    # cost (SentenceTransformer instantiation), independent of routing outcome.
    ensure_model = getattr(pipeline.retriever, "_ensure_model", None)
    if callable(ensure_model):
        ensure_model()
    print(f"Pipeline ready in {time.perf_counter() - t0:.1f}s")

    records = []
    for case in TEST_QUERIES:
        print(f"Running {case['id']}: {case['query'][:70]!r}")
        record = run_query(pipeline, case)
        records.append(record)
        status = "PASS" if record["overall_pass"] else "FAIL"
        print(f"  -> {status}  route={record['actual_route']} scopes={record['actual_scopes']}")

    summary = compute_summary(records)

    results_path = OUTPUT_DIR / "knowledge_pipeline_results.json"
    with open(results_path, "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "records": records}, f, indent=2)
    print(f"\nWrote {results_path}")

    report_md = build_markdown_report(records, summary)
    report_path = OUTPUT_DIR / "knowledge_pipeline_report.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_md)
    print(f"Wrote {report_path}")

    print("\n=== Summary ===")
    print(f"Routing pass rate: {summary['pass_rate']:.1%} ({summary['n_pass']}/{summary['total']})")
    print(f"Avg total latency: {summary['avg_total_latency_ms']:.1f} ms")


if __name__ == "__main__":
    main()
