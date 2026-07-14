# V2 Enterprise Chatbot — Product Business Requirements Document

| Field | Value |
|-------|--------|
| **Product** | V2 Enterprise Assistant (Chatbot) |
| **Repository** | `chatbotv2` |
| **Version** | 1.0 |
| **Date** | 2026-07-14 |
| **Status** | Ready for developer handoff |
| **Audience** | Backend, ML, Frontend, DevOps |
| **Code config source** | `app/config.py`, `config/corpus_scopes.yaml`, `app/routing/intent_metadata.py` |
| **Full technical companion** | [`ENTERPRISE_ASSISTANT_BRD_AND_SPEC.md`](./ENTERPRISE_ASSISTANT_BRD_AND_SPEC.md) |

---

## 1. Executive summary

### Problem

Employees repeatedly ask HR, IT, Finance, PMO, and Admin questions across email, Slack/Teams, SharePoint, and helpdesks. Answers are slow, inconsistent, and often ungrounded.

### Solution

Build a **router-first enterprise chatbot** that:

1. Understands natural-language questions (English / Hinglish-tolerant).
2. Classifies **domain + intent** (6 domains, 48 intents).
3. Extracts **slots** (NER) and fills identity slots from **SSO auth context**.
4. Routes to:
   - **API** — live systems of record (leave, payroll, tickets, etc.)
   - **Policy** — scoped retrieval + extractive QA + citations (no free generative answers)
   - **Hybrid** — controlled SLM for troubleshooting / chitchat / help
5. Answers, clarifies missing slots, or safely refuses / escalates.

### Success

Accurate cited policy answers and correct transactional answers within seconds; fail-closed when confidence or data is insufficient; SSO + auditability in production.

---

## 2. Business requirements

| ID | Requirement |
|----|-------------|
| BR-1 | Natural-language Q&A — no command syntax |
| BR-2 | Authenticated identity — no cross-employee private data without authorization |
| BR-3 | Policy answers must cite document title + supporting excerpt |
| BR-4 | Ask clarifying questions when required slots are missing |
| BR-5 | Refuse / escalate out-of-scope, low-confidence, or unsafe queries |
| BR-6 | Audit every turn (request id, user, intent, route, latency, outcome) |
| BR-7 | Only approved corpus documents for Policy answers; versioned re-index |
| BR-8 | Multi-turn sessions with limited dialogue state (last intent, pending slots) |
| BR-9 | Admin observability (latency, rejects, top intents, failed retrievals) |
| BR-10 | Enable/disable intents or domains via config without redeploying models |

### Out of scope (v1)

- Autonomous multi-step agents that modify systems without user confirmation
- Public consumer chatbot
- Full Hindi UI (Hinglish NLU tolerance is in-scope)
- Video/audio corpus for extractive QA
- Legal/medical advice beyond published company policy text

---

## 3. Domains & channels

### Domains (v1)

| Domain | Examples |
|--------|----------|
| HR | Leave, attendance, onboarding/offboarding, handbook, performance |
| Finance | Salary, payslip, reimbursements, insurance, claims, tax, payroll |
| IT | Assets, access, VPN, password, unlock, issues, security policy |
| PMO | Projects, allocation, timesheets, project policy |
| Administration | Travel, facilities, parking, visitor, timings, cafeteria |
| General | Greeting, help, thanks, clarification, fallback, chitchat |

### Channels

| Channel | Priority |
|---------|----------|
| Web chat / internal portal | P0 |
| REST API for internal apps | P0 |
| Microsoft Teams bot | P1 |
| Slack | P2 |

---

## 4. What is already built vs what to build

| Capability | Status |
|------------|--------|
| Intent/domain MiniLM multitask classifier | **Done** (~99% domain / ~96% intent on synthetic eval) |
| Policy router + corpus scopes + fail-closed | **Done** |
| Retrieve → rerank → extractive QA + citations | **Done** (`default` pipeline) |
| Length-capped Policy pipeline | **Done** (CLI/eval; wire into API via `PIPELINE_MODE`) |
| FastAPI `POST /knowledge/ask` | **Done** — **no auth; do not ship to prod as-is** |
| Local index + optional pgvector retriever | **Done** |
| NER / API handlers / Hybrid SLM | **Designed only** (`INTENT_METADATA`) |
| Chat UI, sessions, SSO, Docker/K8s | **Missing** |
| Real SharePoint policy corpus | **Synthetic placeholders only** |

---

## 5. System architecture (target)

```
Channels (Web / Teams / REST)
        │ HTTPS + SSO/JWT
        ▼
FastAPI Gateway (auth, rate limit, request id, sessions)
        │
        ▼
Chat Orchestrator
  1. Load session
  2. NLU: IntentClassifier + NER
  3. Router (INTENT_METADATA + confidence + feature flags)
  4. Slot resolver (user / auth / external / system)
  5. Dispatch handler
  6. Persist turn + metrics
   ┌────────────┬─────────────────┬──────────────┐
   ▼            ▼                 ▼
 API path    Policy path       Hybrid/SLM
 (templates) (retrieve→rerank   (kill-switch)
              →extractive QA)
   ▼            ▼                 ▼
 HRMS/ITSM   Vector DB         Approved SLM
 Finance     + policy corpus   endpoint
```

### Policy path (implemented)

```
Query → IntentClassifier → PolicyRouter → Corpus scopes
     → Retriever (local | postgres) → PassageReranker
     → ExtractiveQA (default | length_capped)
     → format_response (answer + citations)
```

**Code:** `app/pipeline/knowledge_pipeline.py`, `app/pipeline/length_capped_pipeline.py`  
**Today’s API:** `POST /knowledge/ask` (always default pipeline)  
**CLI:** `python scripts/ask_cli.py [--pipeline length_capped] [--debug]`

---

## 6. Models (normative)

| Role | Model / artifact | Specs | Code |
|------|------------------|-------|------|
| **Intent + domain** | Local multitask MiniLM at `model_results/minilm_multitask_results/minilm_multitask/` (base: `sentence-transformers/all-MiniLM-L6-v2`) | Hidden **384**; **6** domains; **48** intents; dropout **0.1**; loss weights domain **0.3** / intent **0.7**; tokenizer `max_length` **64** | `app/nlu/` |
| **Embeddings** | `sentence-transformers/all-MiniLM-L6-v2` | Vector **384**, L2-normalized | `ingest.py`, `retrieve.py` |
| **Reranker** | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Scores `(query, passage)` | `app/knowledge/rerank.py` |
| **Extractive QA** | `deepset/minilm-uncased-squad2` | Span extract only — **not generative** | `qa_engine*.py` |
| **NER (to build)** | spaCy / token-classifier / GLiNER (TBD) | User-sourced slots from intent catalog | Phase 2 |
| **Hybrid SLM (to build)** | Approved hosted SLM (Azure OpenAI mini / Phi / Llama) | Kill-switch required | Phase 3 |

### Classifier artifact files (ship together)

| File | Purpose |
|------|---------|
| `encoder/` | HF encoder weights |
| `heads.pt` | Domain + intent linear heads |
| `multitask_config.json` | Architecture + training hyperparams |
| `label_maps.json` | Label id ↔ string |
| `tokenizer.json` / `tokenizer_config.json` | Tokenizer |

**Hard rule:** Policy answers in v1 must be extractive span + citations. Do not use unconstrained ChatGPT-style generation for Policy.

---

## 7. All parameters & environment variables

Source of truth: `app/config.py` (Pydantic Settings + `.env`).

### 7.1 Paths

| Setting | Default | Env |
|---------|---------|-----|
| `intent_model_dir` | `model_results/minilm_multitask_results/minilm_multitask` | `INTENT_MODEL_DIR` |
| `corpus_scopes_path` | `config/corpus_scopes.yaml` | `CORPUS_SCOPES_PATH` |
| `fixture_corpus_path` | `eval/fixtures/corpus_chunks.jsonl` | `FIXTURE_CORPUS_PATH` |
| `policies_dir` | `data/policies` | `POLICIES_DIR` |
| `policies_index_cache_dir` | `data/policies/.index_cache` | (follows `POLICIES_DIR`) |

### 7.2 Model IDs

| Setting | Default | Env |
|---------|---------|-----|
| `embedding_model_id` | `sentence-transformers/all-MiniLM-L6-v2` | `EMBEDDING_MODEL_ID` |
| `reranker_model_id` | `cross-encoder/ms-marco-MiniLM-L-6-v2` | `RERANKER_MODEL_ID` |
| `qa_model_id` | `deepset/minilm-uncased-squad2` | `QA_MODEL_ID` |

Changing embedding model requires a **full re-ingest**.

### 7.3 Retrieval / routing / QA (`default` pipeline)

| Setting | Default | Env | Notes |
|---------|---------|-----|-------|
| `retrieve_top_n` | **20** | `RETRIEVE_TOP_N` | Clamped to in-scope chunk count |
| `rerank_top_k` | **5** | `RERANK_TOP_K` | Typical prod range 3–5 |
| `intent_confidence_floor` | **0.25** | `INTENT_CONFIDENCE_FLOOR` | Raise toward 0.35–0.50 on prod logs |
| `qa_score_threshold` | **0.01** | `QA_SCORE_THRESHOLD` | Poorly calibrated — **must retune on real corpus before GA** |
| `max_answer_chars` | **800** | `MAX_ANSWER_CHARS` | Default answer char cap |

### 7.4 Length-capped pipeline

Set `PIPELINE_MODE=length_capped`.

| Setting | Default | Env | Meaning |
|---------|---------|-----|---------|
| `pipeline_mode` | `default` | `PIPELINE_MODE` | `default` \| `length_capped` |
| `max_query_chars` | **500** | `MAX_QUERY_CHARS` | Hard reject if over length |
| `max_seq_len` | **384** | `MAX_SEQ_LEN` | HF QA max sequence |
| `max_answer_len` | **64** | `MAX_ANSWER_LEN` | Max answer tokens |
| `max_answer_chars_capped` | **300** | `MAX_ANSWER_CHARS_CAPPED` | Hard answer char cap |

| Aspect | `default` | `length_capped` |
|--------|-----------|-----------------|
| QA | Concat chunks → one call | Per-chunk QA; pick best span |
| Overlong query | Tokenizer truncate | Hard reject |
| Answer budget | 800 chars | 64 tok + 300 chars |
| API today | Used by `/knowledge/ask` | CLI only until wired |

### 7.5 Backend / runtime

| Setting | Default | Env |
|---------|---------|-----|
| `retrieval_backend` | `local` | `RETRIEVAL_BACKEND` (`local` \| `postgres`) |
| `database_url` | `None` | `DATABASE_URL` |
| `project_id` | `None` | `PROJECT_ID` |
| `use_local_retriever` | `True` | `USE_LOCAL_RETRIEVER` (deprecated) |
| `device` | `cpu` | `DEVICE` (`cpu` \| `cuda` \| `auto`) |

### 7.6 Ingest chunking (code constants in `app/knowledge/ingest.py`)

| Constant | Value |
|----------|-------|
| `CHUNK_TARGET_WORDS` | **90** |
| `CHUNK_MIN_WORDS` | **20** |
| `CHUNK_OVERLAP_WORDS` | **20** |
| Indexed | `.txt`, `.md`, `.pdf` |
| Skipped | `.mp4`, `.xspf`, `.mov`, `.avi`, `.mkv`, `.pptx`, `.ppt` |

Re-index: `python -m app.knowledge.ingest [--force]`

### 7.7 Production env to add (not in `app/config.py` yet)

| Variable | Purpose |
|----------|---------|
| `OIDC_TENANT_ID` / `OIDC_CLIENT_ID` / `OIDC_AUDIENCE` / `OIDC_JWKS_URL` | SSO JWT |
| `REDIS_URL` | Cache / rate limits |
| `SLM_ENDPOINT` / `SLM_API_KEY` / `SLM_MODEL` / `SLM_KILL_SWITCH` | Hybrid path |
| `FEATURE_FLAGS_PATH` | Intent enablement |
| `CORS_ALLOW_ORIGINS` | UI origins |
| `CHAT_RETENTION_DAYS` | Default **90** |
| `MAX_MESSAGE_CHARS` | Suggest **2000** |
| `RATE_LIMIT_PER_MINUTE` | Per user/IP |

---

## 8. Corpus scopes

File: `config/corpus_scopes.yaml`

| Scope | Path filter |
|-------|-------------|
| `hr_handbook` | `HR/` + handbook filename filters |
| `it_isms` | `IT/ISMS/` |
| `finance_accident` | `Finance/Health Policies/Accident policy/` |
| `finance_mediclaim` | Aditya Birla mediclaim paths |
| `finance_gtl` | Group Term Life paths |
| `finance_health_all` | `Finance/Health Policies/` |

| Intent(s) | Scopes |
|-----------|--------|
| leave_policy, onboarding, offboarding, handbook_query, performance_policy, travel_policy | `[hr_handbook]` |
| security_policy | `[it_isms]` |
| insurance_policy, claim_process | `[finance_health_all]` (narrow by insurance type) |
| reimbursement_policy, project_policy | `[]` → **fail-closed** |

Insurance narrowing: accident/gpa → `finance_accident`; mediclaim/health → `finance_mediclaim`; gtl/term life → `finance_gtl`.

---

## 9. Target APIs

### Production (to build)

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Liveness |
| GET | `/ready` | Models + DB ready |
| POST | `/v1/chat` | Main chat (SSO required) |
| GET | `/v1/sessions` | List sessions |
| POST | `/v1/feedback` | Thumbs up/down |
| POST | Admin reindex | Authenticated corpus rebuild |

Deprecate unauthenticated `/knowledge/ask` in production.

### `POST /v1/chat` — request

```json
{
  "session_id": "uuid-or-null",
  "message": "What is the maternity leave policy?",
  "client_context": { "channel": "web", "locale": "en" }
}
```

### `POST /v1/chat` — response (answer)

```json
{
  "ok": true,
  "session_id": "uuid",
  "turn_id": "uuid",
  "reply": {
    "type": "answer",
    "text": "Eligible female employees are entitled to 26 weeks...",
    "citations": [
      {
        "title": "HR Global Employee Handbook",
        "path": "HR/....pdf",
        "excerpt": "Maternity Leave: Eligible female employees...",
        "scores": { "rerank": 3.45, "vector": 0.68 }
      }
    ]
  },
  "routing": {
    "domain": "HR",
    "intent": "leave_policy",
    "intent_confidence": 0.87,
    "source": "Policy",
    "response_type": "extractive_qa"
  },
  "timings_ms": {
    "classify_ms": 16,
    "retrieve_ms": 22,
    "rerank_ms": 70,
    "qa_ms": 90,
    "total_ms": 220
  }
}
```

**Reply types:** `answer` | `clarify` | `reject` | `confirm` | `error`

### Auth context (from JWT — never from user text alone for self-service)

```json
{
  "employee_id": "E12345",
  "email": "user@company.com",
  "display_name": "Amisha Singh",
  "roles": ["employee"],
  "department": "Engineering",
  "location": "IN",
  "project_id": "optional-kb-project"
}
```

---

## 10. Routing algorithm (normative)

```
1. classify(utterance) → domain, intent, confidences
2. if conf_intent < INTENT_CONFIDENCE_FLOOR → reject/fallback
3. meta = INTENT_METADATA[intent]
4. if feature_flag(intent) off → reject (“not available yet”)
5. merge slots: NER + session pending + auth_context + system defaults
6. if required_slots incomplete → clarify
7. dispatch by meta.source:
     API    → backend client(api_name, slots) → template
     Policy → knowledge_pipeline(query, entities, scopes)
     Hybrid → SLM (+ optional retrieve/API), kill-switch aware
8. persist turn; return reply
```

**Slot sources:** `user` | `auth_context` | `external` | `system`  
Code: `app/routing/intent_metadata.py`

---

## 11. Intent catalog (48)

| Intent | Domain | Source | Response | API / notes |
|--------|--------|--------|----------|-------------|
| leave_balance | HR | API | template | get_leave_balance |
| leave_policy | HR | Policy | extractive_qa | — |
| leave_application | HR | API | template | submit_leave_request (confirm) |
| holiday_calendar | HR | API | template | get_holidays |
| attendance | HR | API | template | get_attendance |
| employee_profile | HR | API | template | get_employee_profile |
| reporting_manager | HR | API | template | get_reporting_manager |
| organization_structure | HR | API | template | get_organization_structure |
| onboarding | HR | Policy | extractive_qa | — |
| offboarding | HR | Policy | extractive_qa | — |
| handbook_query | HR | Policy | extractive_qa | — |
| performance_policy | HR | Policy | extractive_qa | — |
| salary | Finance | API | template | get_salary (sensitive) |
| payslip | Finance | API | template | get_payslip |
| reimbursement_status | Finance | API | template | get_reimbursement_status |
| reimbursement_policy | Finance | Policy | extractive_qa | fail-closed today |
| insurance_policy | Finance | Policy | extractive_qa | — |
| claim_status | Finance | API | template | get_claim_status |
| claim_process | Finance | Policy | extractive_qa | — |
| tax_documents | Finance | API | template | get_tax_documents |
| payroll_schedule | Finance | API | template | get_payroll_schedule |
| asset_request | IT | API | template | request_asset (confirm) |
| software_request | IT | API | template | request_software (confirm) |
| access_request | IT | API | template | request_access (confirm) |
| vpn_help | IT | Hybrid | slm | get_vpn_troubleshooting |
| password_reset | IT | API | template | reset_password (confirm) |
| account_unlock | IT | API | template | unlock_account (confirm) |
| hardware_issue | IT | Hybrid | slm | report_hardware_issue |
| software_issue | IT | Hybrid | slm | report_software_issue |
| security_policy | IT | Policy | extractive_qa | — |
| project_assignment | PMO | API | template | get_project_assignment |
| project_details | PMO | API | template | get_project_details |
| resource_allocation | PMO | API | template | get_resource_allocation |
| timesheet_status | PMO | API | template | get_timesheet_status |
| timesheet_submission | PMO | API | template | submit_timesheet (confirm) |
| project_policy | PMO | Policy | extractive_qa | fail-closed today |
| travel_policy | Admin | Policy | extractive_qa | — |
| office_facility | Admin | API | template | book_facility |
| parking | Admin | API | template | get_parking_info |
| visitor_pass | Admin | API | template | request_visitor_pass |
| office_timings | Admin | API | template | get_office_timings |
| cafeteria | Admin | API | template | get_cafeteria_menu |
| greeting | General | Hybrid | slm | — |
| thanks | General | Hybrid | slm | — |
| help | General | Hybrid | slm | — |
| clarification | General | Hybrid | slm | — |
| fallback | General | Hybrid | slm | — |
| chitchat | General | Hybrid | slm | — |

---

## 12. Persistence (logical schema)

**sessions:** id, user_employee_id, channel, created/updated/expires, state_json (pending_slots, last_intent)

**turns:** id, session_id, role, content, routing_json, citations_json, timings_json, outcome, created_at

**feedback:** turn_id, rating (-1/1), comment, created_at

**corpus_chunks (pgvector):** id, project_id, path, title, content, embedding vector(384), metadata, content_hash, updated_at

---

## 13. Non-functional requirements

| ID | Requirement |
|----|-------------|
| NFR-01 | Latency: Policy p50 ≤1.5s warm, p95 ≤5s (CPU); API path p95 ≤3s excl. upstream |
| NFR-02 | Availability 99.5% monthly (business hours OK for v1) |
| NFR-03 | ≥50 concurrent users initially; scale plan for 500 |
| NFR-04 | TLS + SSO; secrets in vault/env only |
| NFR-05 | Chat retention default 90 days; PII minimization in logs |
| NFR-06 | Structured JSON logs; QPS, latency, route mix, reject rate |
| NFR-07 | CI blocks deploy if intent/knowledge eval gates fail |
| NFR-08 | RPO ≤24h; versioned model artifacts |
| NFR-10 | Thresholds/scopes/flags configurable without code change |

---

## 14. Tech stack

| Layer | Choice |
|-------|--------|
| Language | Python 3.12 |
| API | FastAPI + Uvicorn |
| Validation | Pydantic v2 + pydantic-settings |
| ML | torch, transformers, sentence-transformers |
| Vector DB | PostgreSQL + pgvector |
| App DB | Same Postgres |
| Auth | Azure AD / Entra OIDC + JWT |
| Cache | Redis (optional) |
| Frontend | React + TypeScript (Vite) + MSAL |
| Hybrid SLM | Approved hosted endpoint + kill-switch |
| Deploy | Docker; K8s or Azure Container Apps |
| Observability | OpenTelemetry + Prometheus/Grafana (or Azure Monitor) |

Current deps: see `requirements.txt`.

---

## 15. Build plan

| Phase | Goal | Weeks (indicative) |
|-------|------|--------------------|
| **0** | Real corpus + calibrate `QA_SCORE_THRESHOLD` / confidence floor + golden eval | 1–2 |
| **1** | SSO + `/v1/chat` + sessions + React UI + Policy MVP pilot | 2–3 |
| **2** | NER + API adapters + templates + write confirm flows | 3–4 |
| **3** | Hybrid SLM + remaining domains + Teams (P1) | 3–4 |
| **4** | Load test, retention, runbooks, GA | 2–3 |

### Phase 1 acceptance (Policy MVP)

- [ ] SSO required on all chat endpoints
- [ ] Real corpus indexed (not synthetic in prod)
- [ ] Citations on ≥95% successful Policy answers
- [ ] Golden-set pass ≥85% on real docs
- [ ] Fail-closed for empty scopes
- [ ] p95 latency ≤5s warm
- [ ] Audit log per turn
- [ ] Dockerized deploy documented

### KPIs (6 months post-GA)

| KPI | Target |
|-----|--------|
| L1 ticket deflection (covered intents) | ≥40% |
| Thumbs-up rate | ≥75% |
| Policy hallucination on golden set | &lt;2% |
| Critical wrong-answer Sev-1 | 0 |

---

## 16. Eval gates

| Suite | Script | Gate |
|-------|--------|------|
| Intent classifier | `scripts/evaluate_intent_classifier.py` | Acc ≥0.95 synthetic; ≥0.90 human prod sample |
| Knowledge (default) | `scripts/evaluate_knowledge_pipeline.py` | ≥0.85 on **real** golden set before Policy GA |
| Knowledge (length-capped) | `scripts/evaluate_length_capped_pipeline.py` | Baseline documented |
| Fixture smoke | `eval/run_eval.py` | CI smoke |

**Caveat:** Scores on synthetic `data/policies/` are not production evidence.

---

## 17. Local developer quick-start

```bash
pip install -r requirements.txt

# Index local (placeholder) policies
python -m app.knowledge.ingest --force

# Interactive CLI
python scripts/ask_cli.py
python scripts/ask_cli.py --pipeline length_capped --debug

# HTTP API (default pipeline; no auth)
uvicorn app.api.main:app --host 0.0.0.0 --port 8000
# POST /knowledge/ask  {"query":"What is maternity leave?"}

# Evals
python scripts/evaluate_intent_classifier.py
python scripts/evaluate_knowledge_pipeline.py
python scripts/evaluate_length_capped_pipeline.py
```

---

## 18. Related documents

| Doc | Role |
|-----|------|
| [`ENTERPRISE_ASSISTANT_BRD_AND_SPEC.md`](./ENTERPRISE_ASSISTANT_BRD_AND_SPEC.md) | Full BRD + journeys + security + risks + approval |
| `MASTER_DATASET_FORMAT.md` | Training record schema |
| `data/policies/README.md` | Synthetic corpus warning |
| `eval_results/README.md` | Eval caveats |
| `app/routing/intent_metadata.py` | Live intent routing metadata |
| `app/config.py` | Live runtime defaults |

---

## Document approval

| Role | Name | Date | Signature |
|------|------|------|-----------|
| Product owner | | | |
| Engineering lead | | | |
| Security | | | |
| HR content owner | | | |
| IT content owner | | | |

---

*End of Product BRD — hand this file to developers as the primary build contract.*
