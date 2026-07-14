# `data/policies/` — SYNTHETIC placeholder policy corpus

**This corpus is illustrative, not real.** Every `.txt` file under this folder is a
hand-written stand-in for a real SharePoint policy document listed in the approved plan
(`c:\Users\amisha.singh\.cursor\plans\knowledge_path_qa_3741b89b.plan.md`). Neither a live
Postgres/pgvector database nor the real PDF files were available in this environment, so
this synthetic corpus exists purely so the knowledge-route pipeline (retrieve → rerank →
extractive QA → format) can be built, exercised, and evaluated end-to-end right now.

Every file starts with a `# SYNTHETIC PLACEHOLDER DOCUMENT` comment header and states which
real file it stands in for. Numbers, dates, and clauses inside are plausible-sounding but
**fabricated** — do not use them as a source of truth for actual company policy.

## Folder layout (mirrors the locked SharePoint tree from the plan)

```text
data/policies/
  HR/
    employee_handbook.txt                                        # stands in for the single HR handbook PDF
  IT/
    ISMS/
      corporate_information_security_policy.txt
      information_security_classification_standard.txt
      information_security_risk_management_standard.txt
      isms_awareness_and_communication_plan.txt
      isms_documentation_management_standard.txt
      isms_policy_manual.txt
  Finance/
    Health Policies/
      Accident policy/
        gpa_renewal_policy.txt
      Aditya Birla Health Insurance (Group Mediclaim)/
        group_mediclaim_policy.txt
        volo_portal_claim_manual.txt
      Group_Term_Life_Insurance/
        gtl_policy.txt
```

This mirrors `config/corpus_scopes.yaml` path prefixes exactly (paths are relative to
`data/policies/`), so the `local` retrieval backend's scope filtering behaves the same way
it would against a real SharePoint-synced Postgres corpus.

## How this is ingested

`app/knowledge/ingest.py` walks this tree, chunks each `.txt` (and, once added, `.pdf` via
`pypdf`) file into ~150-300 word overlapping chunks, embeds them with the configured
sentence-transformers model, and caches the resulting vectors under
`data/policies/.index_cache/` (gitignore-able, rebuilt automatically when a source file's
mtime changes or the cache is missing). `app/knowledge/retrieve.py`'s `LocalIndexRetriever`
loads that cache and serves scoped cosine-similarity search — no database required.

## Swapping in real data (drop-in replacement)

The retrieval interface (`app/knowledge/retrieve.py:build_retriever`) is backend-agnostic.
To move from this synthetic demo to real data, change exactly **one** thing:

- **Real files, still no DB:** replace/add the real PDFs and text-extractable Office docs
  under the matching `data/policies/...` subfolders (keep `RETRIEVAL_BACKEND=local`).
  `ingest.py` will re-chunk and re-embed automatically the next time the index is built
  (delete `data/policies/.index_cache/` or bump `INGEST_FORCE_REBUILD=1` to force it).
- **Real Postgres/pgvector database:** set `RETRIEVAL_BACKEND=postgres` and `DATABASE_URL`
  (plus `PROJECT_ID`) in the environment / `.env`. `PgVectorRetriever` in
  `app/knowledge/retrieve.py` runs the same scoped query pattern adapted from `rag.py`
  against the real `document_chunks` / `documents` / `project_sharepoint_files` tables —
  no other code changes needed.

Everything downstream (reranker, extractive QA, formatter, guardrails, API) is identical
regardless of which backend produced the chunks.
