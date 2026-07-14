# Quick Start

Run commands from the repo root (`chatbotv2/`).

## 1. Setup

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

Optional `.env` (defaults work for local Policy QA):

```env
# RETRIEVAL_BACKEND=local          # default — uses data/policies/
# RETRIEVAL_BACKEND=postgres
# DATABASE_URL=postgresql+asyncpg://...
# PROJECT_ID=...
# PIPELINE_MODE=default            # or length_capped
# INTENT_MODEL_DIR=model_results/minilm_multitask_results/minilm_multitask
```

The trained intent model is expected at `model_results/minilm_multitask_results/minilm_multitask/`. If weights are missing, train via `notebooks/minilm_multitask_train.ipynb` or obtain the artifact separately.

---

## 2. Two extractive QA versions

Both share the same Policy path (classify → route → retrieve → rerank → **extractive QA** → format). Neither uses a generative LLM. Same model family by default: `deepset/minilm-uncased-squad2`.

| | **Default** | **Length-capped** |
|--|-------------|-------------------|
| Engine | `app/knowledge/qa_engine.py` (`ExtractiveQAEngine`) | `app/knowledge/qa_engine_length_capped.py` (`LengthCappedExtractiveQAEngine`) |
| Pipeline | `app/pipeline/knowledge_pipeline.py` | `app/pipeline/length_capped_pipeline.py` |
| Context | Concatenates reranked chunks into one QA context | Runs QA **per chunk** so each pair fits `max_seq_len` |
| Query limit | Soft / none at ask time | Rejects queries longer than `MAX_QUERY_CHARS` (default 500) |
| Answer limit | Soft char trim (`MAX_ANSWER_CHARS`, default 800) | HF `max_answer_len` tokens + hard `MAX_ANSWER_CHARS_CAPPED` (default 300) |
| When to use | Richer multi-passage answers | Chat UI / short replies / strict token budgets |
| Env | `PIPELINE_MODE=default` | `PIPELINE_MODE=length_capped` |
| Eval output | `eval_results/` | `eval_results_length_capped/` |

Knobs (`.env` / settings): `MAX_QUERY_CHARS`, `MAX_SEQ_LEN`, `MAX_ANSWER_LEN`, `MAX_ANSWER_CHARS`, `MAX_ANSWER_CHARS_CAPPED`, `QA_SCORE_THRESHOLD`.

---

## 3. Ask questions (CLI)

```bash
# Default extractive QA (concat context)
python scripts/ask_cli.py
python scripts/ask_cli.py --pipeline default --debug

# Length-capped extractive QA
python scripts/ask_cli.py --pipeline length_capped
python scripts/ask_cli.py --pipeline length_capped --debug
```

Type a question, press Enter. Use `quit` / `exit` / `q` to stop.

---

## 4. Run the API

Default engine (unless `PIPELINE_MODE` is set):

```bash
uvicorn app.api.main:app --host 0.0.0.0 --port 8000
```

Length-capped via env (restart uvicorn after changing):

```bash
# PowerShell
$env:PIPELINE_MODE="length_capped"
uvicorn app.api.main:app --host 0.0.0.0 --port 8000
```

Or keep `PIPELINE_MODE=default` for the concat extractive QA engine.

```bash
curl -X POST http://127.0.0.1:8000/knowledge/ask ^
  -H "Content-Type: application/json" ^
  -d "{\"query\": \"What is the maternity leave policy?\"}"
```

`GET /health` → `{"status":"ok"}`.

Body fields: `query` (required), `entities` (optional scope hints), `include_debug` (bool).

---

## 5. Evaluate

**Intent / domain classifier** (real labels + trained weights):

```bash
python scripts/evaluate_intent_classifier.py
# → eval_results/intent_classifier_report.md
```

**Default extractive QA pipeline** (local placeholder corpus):

```bash
python scripts/evaluate_knowledge_pipeline.py
# → eval_results/knowledge_pipeline_report.md
```

**Length-capped extractive QA pipeline:**

```bash
python scripts/evaluate_length_capped_pipeline.py
# → eval_results_length_capped/knowledge_pipeline_report.md
```

**Offline fixture harness** (tiny corpus, no Postgres; default path):

```bash
python -m eval.run_eval
# or: python scripts/eval_knowledge_path.py
# → model_results/knowledge_path_eval/
```

Interpret reports carefully: see `eval_results/README.md` and `eval_results_length_capped/README.md` (intent numbers are trustworthy; Policy answer text on the synthetic corpus is illustrative only).

---

## 6. Master dataset (intent router training data)

Already generated under `data/generated/`. To rebuild:

```bash
python scripts/generate_intent_data.py
python scripts/enrich_master_dataset.py
```

Verify:

```bash
# PowerShell
(Get-Content data\generated\master_dataset_train.jsonl | Measure-Object -Line).Lines
Get-Content data\generated\master_dataset_train.jsonl -TotalCount 1 | python -m json.tool
```

### Use in training

**Intent classification:**

```python
import json

records = []
with open("data/generated/master_dataset_train.jsonl") as f:
    for line in f:
        records.append(json.loads(line))

X = [r["utterance"] for r in records]
y = [r["intent"] for r in records]
```

**NER (user-sourced slots only):**

```python
for record in records:
    user_slots = [k for k, v in record["slot_source"].items() if v == "user"]
    if not user_slots:
        continue
    utterance = record["utterance"]
    entity_json = record["entity_json"]
    # → convert to BIO / span labels for NER training
```

### Extend the dataset

1. Add intent templates in `scripts/generate_intent_data.py` (`INTENT_TEMPLATES`).
2. Add metadata in `scripts/enrich_master_dataset.py` (`INTENT_METADATA`, `ENTITY_TAXONOMY`).
3. Re-run both scripts.

Full schema: `MASTER_DATASET_FORMAT.md`. Examples: `EXAMPLE_RECORDS.md`.

---

## 7. Retrieval backends

| Mode | When | Config |
|------|------|--------|
| **local** (default) | No DB; indexes `data/policies/` | `RETRIEVAL_BACKEND=local` |
| **postgres** | Real pgvector index | `RETRIEVAL_BACKEND=postgres`, `DATABASE_URL`, `PROJECT_ID`; embedding model must match index |

Policy text under `data/policies/` is a **placeholder** that mirrors the production folder layout. Replace with real documents (or point Postgres at the real index) before trusting answer content. See `data/policies/README.md`.

---

## Files reference

| Path | Purpose |
|------|---------|
| `app/` | NLU, routing, knowledge, pipelines, FastAPI |
| `app/knowledge/qa_engine.py` | Default extractive QA |
| `app/knowledge/qa_engine_length_capped.py` | Length-capped extractive QA |
| `app/pipeline/knowledge_pipeline.py` | Default end-to-end Policy path |
| `app/pipeline/length_capped_pipeline.py` | Length-capped end-to-end path |
| `config/corpus_scopes.yaml` | Corpus scope → path prefixes |
| `scripts/ask_cli.py` | Interactive QA (`--pipeline default\|length_capped`) |
| `scripts/evaluate_knowledge_pipeline.py` | Eval default extractive QA |
| `scripts/evaluate_length_capped_pipeline.py` | Eval length-capped extractive QA |
| `scripts/evaluate_intent_classifier.py` | Intent/domain metrics |
| `eval/` | Offline fixture eval set + runner |
| `data/generated/` | Intent + master JSONL datasets |
| `data/policies/` | Local Policy corpus |
| `model_results/minilm_multitask_results/` | Trained classifier artifact |
| `eval_results/` | Default pipeline + intent reports |
| `eval_results_length_capped/` | Length-capped pipeline reports |
| `docs/` | Product BRD + enterprise spec |
| `QUICK_START.md` | This file |
| `PROJECT_STRUCTURE.md` | Full tree |

---

## Next steps

1. Confirm intent model weights are present; retrain from the notebook if needed.
2. Point retrieval at real policies (files or Postgres).
3. Train NER on `user` slots from the master dataset.
4. Implement API-route handlers for non-Policy intents.
5. Keep both extractive QA variants: use **default** for fuller multi-passage answers, **length_capped** for short/bounded replies.
