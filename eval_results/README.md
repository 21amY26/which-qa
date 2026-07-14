# Evaluation results — summary

This folder holds two independent evaluation reports produced by
`scripts/evaluate_intent_classifier.py` and `scripts/evaluate_knowledge_pipeline.py`.
They have **very different trust levels** — read this before interpreting the numbers.

## 1. Intent / domain classifier — `intent_classifier_report.md` ✅ trustworthy as-is

- **Model:** the actual trained weights at
  `model_results/minilm_multitask_results/minilm_multitask/` (MiniLM encoder + domain/intent
  heads), loaded exactly as they were saved after training.
- **Data:** the real, human/LLM-labeled eval split `data/generated/intents_eval.jsonl`
  (2,880 examples covering 6 domains / 48 intents).
- **Result:** domain accuracy **98.99%** (macro F1 **0.9907**), intent accuracy **96.39%**
  (macro F1 **0.9642**), mean single-sample CPU latency **7.6 ms** (p95 **9.2 ms**),
  throughput **~132 samples/sec** on this machine.
- There is **no synthetic substitute anywhere in this report** — every number reflects the
  real trained model against real labels. Full per-domain / per-intent tables, a confusion
  matrix heatmap, a per-intent F1 chart, and a confidence-calibration table are in the
  report and in `intent_classifier_metrics.json`.

Files: `intent_classifier_metrics.json`, `intent_classifier_report.md`,
`intent_confusion_matrix_domain.png`, `intent_per_intent_f1.png`.

## 2. Knowledge (Policy/RAG) pipeline — `knowledge_pipeline_report.md` ⚠️ mechanics demo only

- **What's real:** the intent classifier (same trained weights as above), the routing/gate
  logic, the corpus-scope resolution, the retrieval/rerank/QA/formatter code paths, and all
  latency numbers — these are genuine measurements of genuine code running end-to-end.
- **What's synthetic:** the underlying document corpus. Neither a live Postgres/pgvector
  database (`DATABASE_URL`) nor the real SharePoint PDFs (`HR/...Employee_Handbook...pdf`,
  `IT/ISMS/*.pdf`, `Finance/Health Policies/...pdf`) were available in this environment.
  Retrieval and extractive QA therefore run against a **hand-written, clearly-labeled
  placeholder corpus** under `data/policies/` (see `data/policies/README.md`) that mirrors
  the real folder/file structure but contains fabricated policy text.
- **Result:** routing pass rate **95.0% (19/20)** against hand-labeled expected
  routes/scopes over 20 varied queries (HR leave/handbook, IT/ISMS security, Finance
  accident/mediclaim/GTL insurance, plus adversarial API-gated, fail-closed, and
  no-good-match cases). Average end-to-end latency **~0.3s/query** on CPU (classify ≈8ms,
  retrieve ≈10ms warm, rerank ≈150-350ms, QA ≈100-250ms). The one routing "failure"
  (`it-04`, a laptop-loss question) is a genuine classifier misclassification
  (`asset_request`/API instead of `security_policy`/Policy) surfaced honestly, not a bug in
  the pipeline code — see the per-query detail in the report.
- **Conclusion:** treat routing-accuracy, latency, and "does the plumbing work" as real
  signals. Treat the specific answer text / citation content as illustrative only — it is
  answering from fabricated placeholder policy paragraphs, not real V2 Solutions policy.

Files: `knowledge_pipeline_results.json`, `knowledge_pipeline_report.md`.

## Switching to real data (one-line changes)

The retrieval interface (`app/knowledge/retrieve.py:build_retriever`) is backend-agnostic;
nothing else in the pipeline needs to change.

- **Real files, still no database:** drop the real PDFs (and pypdf-extractable Office
  docs) into the matching `data/policies/...` subfolders, keeping
  `RETRIEVAL_BACKEND=local` (the default). Delete `data/policies/.index_cache/` (or pass
  `--force` to `python -m app.knowledge.ingest`) to force a re-embed of the new files —
  everything else (reranker, QA, formatter, guardrails, API, corpus scope config) is
  unchanged.
- **Real Postgres/pgvector database:** set two environment variables —
  `RETRIEVAL_BACKEND=postgres` and `DATABASE_URL=postgresql+asyncpg://...` (plus
  `PROJECT_ID`) — and `PgVectorRetriever` in `app/knowledge/retrieve.py` runs the same
  scoped query pattern adapted from `rag.py` against the real `document_chunks` /
  `documents` / `project_sharepoint_files` tables.

Re-run both scripts (`python scripts/evaluate_intent_classifier.py` needs no changes since
it never touched the corpus; `python scripts/evaluate_knowledge_pipeline.py` will
automatically pick up the new backend/config) to get real-world retrieval/QA quality
numbers once either of the above is done.

## Known limitations / blockers encountered

- **No live database in this environment** — handled by building the `local` backend
  (`app/knowledge/ingest.py` + `LocalIndexRetriever`) so the whole pipeline runs with zero
  external services. `PgVectorRetriever` (the `postgres` backend) is implemented per the
  plan's adapted `rag.py` pattern but was not exercised live, since no `DATABASE_URL` was
  reachable here.
- **No real policy PDFs in this repo** — handled by the synthetic placeholder corpus under
  `data/policies/` (clearly labeled throughout, see `data/policies/README.md`).
- **HF model downloads (`cross-encoder/ms-marco-MiniLM-L-6-v2`,
  `deepset/minilm-uncased-squad2`)** — this environment *did* have outbound internet/DNS
  access to `huggingface.co`, so both models downloaded successfully; no offline fallback
  was needed. If this pipeline is later run somewhere without internet access, both model
  IDs must be pre-downloaded/cached (or mirrored internally) before first use — the code
  will raise a clear download/connection error rather than silently fabricating output.
- **Extractive QA score calibration** — `deepset/minilm-uncased-squad2`'s pipeline score
  (joint start/end softmax probability over the *concatenated multi-chunk* context) is not
  a tightly calibrated absolute confidence signal on this corpus: correct short-span
  answers were observed scoring anywhere from ~0.94 down to ~0.0001, while clearly
  off-topic queries typically score ~0.0000. `QA_SCORE_THRESHOLD` defaults to a low `0.01`
  to reject only the clearest no-match cases (see `app/config.py` for the full rationale);
  this should be retuned once real production query logs are available.
