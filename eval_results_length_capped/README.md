# Length-capped pipeline evaluation results

Parallel evaluation of the **length-capped** knowledge path
(`LengthCappedKnowledgePipeline`).

## Limits under test

| Knob | Value |
|------|-------|
| `MAX_QUERY_CHARS` (input) | 500 |
| `MAX_SEQ_LEN` (QA model input) | 384 |
| `MAX_ANSWER_LEN` (span tokens) | 64 |
| `MAX_ANSWER_CHARS_CAPPED` (output string) | 300 |

## Trust caveat

Same as `eval_results/`: routing/latency are real; answer text comes from the
**synthetic** `data/policies/` corpus unless you switch to real PDFs or Postgres.

## Aggregate

- Routing pass rate: **95.5%** (21/22)
- Avg total latency: **553.2 ms**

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
