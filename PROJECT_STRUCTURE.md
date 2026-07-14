# Project Structure

```
chatbotv2/
│
├── docs/
│   ├── V2_CHATBOT_PRODUCT_BRD.md            ← Product BRD
│   └── ENTERPRISE_ASSISTANT_BRD_AND_SPEC.md ← Full BRD + technical spec
│
├── app/                                     ← Runtime application
│   ├── config.py                            ← Settings (.env / defaults)
│   ├── api/
│   │   └── main.py                          ← FastAPI: POST /knowledge/ask (PIPELINE_MODE selects QA)
│   ├── nlu/
│   │   ├── classifier.py                    ← MiniLM multi-task loader + predict
│   │   └── multitask_model.py               ← Encoder + domain/intent heads
│   ├── routing/
│   │   ├── router.py                        ← Intent → API / Policy / fail-closed
│   │   ├── intent_metadata.py               ← Intent → source / slots / response type
│   │   └── corpus_map.py                    ← Intent → corpus scopes
│   ├── knowledge/
│   │   ├── ingest.py                        ← Local policy corpus → chunks + index
│   │   ├── retrieve.py                      ← Local or Postgres/pgvector retrieve
│   │   ├── rerank.py                        ← Cross-encoder rerank
│   │   ├── qa_engine.py                     ← Extractive QA #1 — concat context
│   │   ├── qa_engine_length_capped.py       ← Extractive QA #2 — per-chunk + caps
│   │   └── formatter.py                     ← Answer + citations payload
│   └── pipeline/
│       ├── knowledge_pipeline.py            ← Wires default extractive QA
│       └── length_capped_pipeline.py        ← Wires length-capped extractive QA
│
├── config/
│   └── corpus_scopes.yaml                   ← Scope id → path prefixes
│
├── data/
│   ├── generated/                           ← Intent / master datasets
│   │   ├── intents_train.jsonl              ← 11,520 raw utterances
│   │   ├── intents_eval.jsonl               ← 2,880 raw utterances
│   │   ├── master_dataset_train.jsonl       ← Enriched train (router fields)
│   │   └── master_dataset_eval.jsonl        ← Enriched eval
│   └── policies/                            ← Local policy corpus (placeholder txt)
│       ├── README.md
│       ├── HR/  Finance/  IT/ISMS/          ← Mirrors real SharePoint layout
│       └── .index_cache/                    ← Regenerated; do not commit
│
├── eval/
│   ├── run_eval.py                          ← Offline knowledge-path eval harness
│   ├── knowledge_eval_set.jsonl             ← Labeled policy/API queries
│   └── fixtures/
│       └── corpus_chunks.jsonl              ← Tiny fixture corpus (no DB)
│
├── scripts/
│   ├── generate_intent_data.py              ← Synthetic noisy utterances
│   ├── enrich_master_dataset.py             ← intents_* → master_dataset_*
│   ├── ask_cli.py                           ← Interactive QA REPL
│   ├── evaluate_intent_classifier.py        ← Intent/domain metrics → eval_results/
│   ├── evaluate_knowledge_pipeline.py       ← Default pipeline → eval_results/
│   ├── evaluate_length_capped_pipeline.py   ← Length-capped eval → eval_results_length_capped/
│   └── eval_knowledge_path.py               ← Thin wrapper → eval.run_eval
│
├── notebooks/
│   └── minilm_multitask_train.ipynb         ← Train MiniLM multi-task model
│
├── model_results/                           ← Artifacts (weights often gitignored)
│   ├── minilm_multitask_results/
│   │   └── minilm_multitask/                ← Encoder + heads + label maps
│   └── knowledge_path_eval/                 ← Offline fixture-eval outputs
│
├── eval_results/                            ← Intent + default pipeline reports
├── eval_results_length_capped/              ← Length-capped pipeline reports
│
├── requirements.txt
├── .gitignore
│
├── README_MASTER_DATASET.md                 ← Dataset index
├── MASTER_DATASET_FORMAT.md                 ← Schema spec
├── MASTER_DATASET_SUMMARY.md
├── EXAMPLE_RECORDS.md
├── QUICK_START.md                           ← How to run (start here for setup)
└── PROJECT_STRUCTURE.md                     ← This file
```

Legacy/experimental roots (`rag.py`, `schemas.py`, `minilm_train.ipynb`) may still exist; prefer `app/` + `scripts/` + `notebooks/`.

---

## What each layer does

| Layer | Role |
|-------|------|
| **NLU** | Domain + intent classification from trained MiniLM multi-task model |
| **Routing** | Map intent to API / Policy / Hybrid; resolve corpus scopes |
| **Knowledge** | Ingest → retrieve → rerank → extractive QA → format (no generative LLM) |
| **Pipeline** | Two extractive QA modes: `default` (concat) and `length_capped` (per-chunk + limits) |
| **API / CLI** | `uvicorn app.api.main:app` or `python scripts/ask_cli.py --pipeline …` |

### Extractive QA (both kept)

| Variant | Engine | Pipeline | Behavior |
|---------|--------|----------|----------|
| **Default** | `qa_engine.py` | `knowledge_pipeline.py` | One concatenated context over reranked chunks; softer answer trim |
| **Length-capped** | `qa_engine_length_capped.py` | `length_capped_pipeline.py` | Per-chunk QA within `max_seq_len`; hard query/answer caps |

CLI: `--pipeline default` or `--pipeline length_capped`. Evals: `evaluate_knowledge_pipeline.py` vs `evaluate_length_capped_pipeline.py`.

Default retrieval is **local** over `data/policies/` (self-contained). Set `RETRIEVAL_BACKEND=postgres` (+ `DATABASE_URL`, `PROJECT_ID`) for pgvector.

---

## Master dataset (brief)

Enriched records in `data/generated/master_dataset_*.jsonl` add router fields on top of raw intents:

- `entity_json`, `api_name`, `required_slots`
- `source` — API / Policy / Hybrid
- `response_type` — template / extractive_qa / slm
- `slot_source` — `user` / `auth_context` / `external` / `system`

See `MASTER_DATASET_FORMAT.md` and `EXAMPLE_RECORDS.md` for the full schema and sample flows.

**Stats:** 14,400 records · 11,520 / 2,880 train/eval · 6 domains · 48 intents.

---

## Checklist

Done:
- [x] Synthetic intent data + master-dataset enrichment
- [x] MiniLM multi-task classifier training notebook
- [x] Knowledge path (retrieve → rerank → extractive QA)
- [x] Both extractive QA variants (default concat + length-capped) and their pipelines
- [x] FastAPI + interactive CLI (`--pipeline` for either QA version)
- [x] Eval harnesses + baselines under `eval_results/` and `eval_results_length_capped/`

Next:
- [ ] Swap placeholder `data/policies/` for real SharePoint PDFs (or Postgres index)
- [ ] Train / wire NER for `user`-sourced slots
- [ ] API-route handlers beyond the Policy gate
- [ ] Production response templates + SLM path where `response_type` requires it
