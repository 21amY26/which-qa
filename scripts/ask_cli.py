"""
Interactive terminal REPL for knowledge-path QA pipelines.

Usage (from repo root):
  python scripts/ask_cli.py
  python scripts/ask_cli.py --pipeline default
  python scripts/ask_cli.py --pipeline length_capped
  python scripts/ask_cli.py --pipeline multi_span
  python scripts/ask_cli.py --pipeline multi_span --debug

Type a question and press Enter. Type quit / exit / q to stop.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.pipeline.length_capped_pipeline import build_pipeline  # noqa: E402


def _print_separator() -> None:
    print("-" * 64)


def _print_response(resp: dict[str, Any], *, debug: bool = False) -> None:
    routing = resp.get("routing") or {}
    timings = resp.get("timings_ms") or {}

    print()
    _print_separator()
    pipe = routing.get("pipeline") or "default"
    print(f"Pipeline  : {pipe}")
    print(f"Route     : {resp.get('route')}")
    print(
        f"Intent    : {routing.get('domain')} / {routing.get('intent')} "
        f"(intent conf={routing.get('intent_confidence')}, "
        f"domain conf={routing.get('domain_confidence')})"
    )
    scopes = routing.get("corpus_scopes_used") or []
    if scopes:
        print(f"Scopes    : {', '.join(scopes)}")
    if pipe == "length_capped":
        print(
            f"Limits    : query≤{routing.get('max_query_chars')} chars, "
            f"seq≤{routing.get('max_seq_len')}, "
            f"answer≤{routing.get('max_answer_len')} tok / "
            f"{routing.get('max_answer_chars')} chars"
            + (
                f" (this query={routing.get('query_chars')} chars)"
                if routing.get("query_chars") is not None
                else ""
            )
        )
    elif pipe == "multi_span":
        print(
            f"Multi-span: query soft-cap≤{routing.get('max_query_chars')} chars, "
            f"seq≤{routing.get('max_seq_len')}, "
            f"span≤{routing.get('max_answer_len')} tok, "
            f"answer≤{routing.get('max_answer_chars')} chars, "
            f"max_spans={routing.get('max_spans')}"
            + (
                f" (this query={routing.get('query_chars')} chars)"
                if routing.get("query_chars") is not None
                else ""
            )
        )
    if resp.get("message") and resp.get("route") != "policy":
        print(f"Message   : {resp.get('message')}")

    answer = resp.get("answer")
    if answer:
        score = resp.get("answer_score")
        score_s = f"  (QA score={score:.4f})" if isinstance(score, (int, float)) else ""
        print(f"\nAnswer{score_s}  [{len(answer)} chars]:")
        print(answer)
    elif resp.get("ok") is False and resp.get("route") == "policy":
        print("\nAnswer:")
        print(resp.get("message") or "(no answer)")

    citations = resp.get("citations") or []
    if citations:
        print("\nCitations:")
        for i, c in enumerate(citations, start=1):
            title = c.get("document_title") or "(untitled)"
            path = c.get("source_path") or ""
            rr = c.get("rerank_score")
            vs = c.get("vector_score")
            extras = []
            if rr is not None:
                extras.append(f"rerank={rr:.4f}")
            if vs is not None:
                extras.append(f"vector={vs:.4f}")
            extra_s = f"  [{', '.join(extras)}]" if extras else ""
            print(f"  {i}. {title}")
            if path:
                print(f"     {path}{extra_s}")
            elif extra_s:
                print(f"     {extra_s.strip()}")

    if timings:
        total = timings.get("total_ms")
        parts = [
            f"classify={timings.get('classify_ms')}ms",
            f"retrieve={timings.get('retrieve_ms')}ms",
            f"rerank={timings.get('rerank_ms')}ms",
            f"qa={timings.get('qa_ms')}ms",
        ]
        total_s = f"total={total}ms" if total is not None else ""
        print(f"\nLatency   : {', '.join(parts)}" + (f" | {total_s}" if total_s else ""))

    if debug:
        top = routing.get("top_intents") or []
        if top:
            print(f"Top intents: {top}")
        reason = routing.get("reason")
        if reason:
            print(f"Reason    : {reason}")
        dbg = resp.get("debug") or {}
        reranked = dbg.get("reranked") or []
        if reranked:
            print("\nReranked chunks (debug):")
            for c in reranked[:5]:
                print(
                    f"  - [{c.get('chunk_id')}] "
                    f"rerank={c.get('rerank_score')} "
                    f"vector={c.get('vector_score')}"
                )
                text = (c.get("chunk_text") or "")[:160].replace("\n", " ")
                print(f"    {text}...")
    _print_separator()
    print()


def main() -> int:
    parser = argparse.ArgumentParser(description="Interactive knowledge-path QA CLI")
    parser.add_argument(
        "--pipeline",
        choices=["default", "length_capped", "multi_span"],
        default="default",
        help=(
            "Pipeline variant: default (concat single-span), "
            "length_capped (hard caps + single best span), "
            "multi_span (full-capacity input + multi-chunk span aggregation)"
        ),
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Show top intents, route reason, and reranked chunk previews",
    )
    args = parser.parse_args()

    print(f"Loading '{args.pipeline}' knowledge pipeline (models may take a moment)...")
    pipeline = build_pipeline(args.pipeline)
    if args.pipeline == "length_capped":
        s = pipeline.settings
        print(
            f"Limits: MAX_QUERY_CHARS={s.max_query_chars}, "
            f"MAX_SEQ_LEN={s.max_seq_len}, "
            f"MAX_ANSWER_LEN={s.max_answer_len}, "
            f"MAX_ANSWER_CHARS_CAPPED={s.max_answer_chars_capped}"
        )
    elif args.pipeline == "multi_span":
        s = pipeline.settings
        print(
            f"Multi-span: MAX_QUERY_CHARS={s.multi_span_max_query_chars} (soft), "
            f"MAX_SEQ_LEN={s.multi_span_max_seq_len}, "
            f"MAX_ANSWER_LEN={s.multi_span_max_answer_len}, "
            f"MAX_ANSWER_CHARS={s.multi_span_max_answer_chars}, "
            f"MAX_SPANS={s.multi_span_max_spans}"
        )
    print("Ready. Type a question, or quit / exit / q to stop.\n")

    while True:
        try:
            query = input("You> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye.")
            return 0

        if not query:
            continue
        if query.lower() in {"quit", "exit", "q"}:
            print("Bye.")
            return 0

        try:
            resp = pipeline.ask(query, include_debug=args.debug)
        except Exception as exc:  # noqa: BLE001 — show user-facing error in REPL
            print(f"\nError: {exc}\n")
            continue

        _print_response(resp, debug=args.debug)


if __name__ == "__main__":
    raise SystemExit(main())
