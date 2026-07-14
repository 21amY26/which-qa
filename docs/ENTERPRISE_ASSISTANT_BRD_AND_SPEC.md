# V2 Enterprise Assistant — Business Requirements Document & Full Technical Specification

| Field | Value |
|-------|--------|
| **Document title** | Enterprise Assistant BRD + Technical Spec + Build Plan |
| **Product name** | V2 Enterprise Assistant (Chatbot) |
| **Repository** | `chatbotv2` |
| **Version** | 1.1 |
| **Status** | Ready for developer handoff |
| **Date** | 2026-07-14 |
| **Owner** | Product / Engineering (V2 Tech Ventures) |
| **Related artifacts** | `MASTER_DATASET_FORMAT.md`, `app/routing/intent_metadata.py`, `config/corpus_scopes.yaml`, `app/pipeline/knowledge_pipeline.py`, `app/pipeline/length_capped_pipeline.py`, `app/config.py` |
| **Audience** | Backend, ML, Frontend, DevOps — treat this as the normative build contract |

---

## Table of contents

1. [Executive summary](#1-executive-summary)
2. [Business context & objectives](#2-business-context--objectives)
3. [Stakeholders & personas](#3-stakeholders--personas)
4. [Scope](#4-scope)
5. [Business requirements](#5-business-requirements)
6. [Functional requirements](#6-functional-requirements)
7. [Non-functional requirements](#7-non-functional-requirements)
8. [User journeys](#8-user-journeys)
9. [System architecture](#9-system-architecture)
10. [Technical specifications](#10-technical-specifications) — auth, APIs, DB, routing, **model catalog**, **all params/env**, scopes, eval
11. [Tech stack](#11-tech-stack)
12. [Security, privacy & compliance](#12-security-privacy--compliance)
13. [Data & integrations](#13-data--integrations)
14. [Current state vs target state](#14-current-state-vs-target-state)
15. [Build plan (phased delivery)](#15-build-plan-phased-delivery)
16. [Acceptance criteria & KPIs](#16-acceptance-criteria--kpis)
17. [Risks & mitigations](#17-risks--mitigations)
18. [Appendices](#18-appendices) — intent catalog, slots, **full env var table**, DoD, local quick-start

---

## 1. Executive summary

### 1.1 Problem

Employees today ask the same HR, IT, Finance, PMO, and Admin questions across email, Slack/Teams, SharePoint, and helpdesks. Answers are slow, inconsistent, and often ungrounded. Policy lookups require hunting PDFs; transactional questions (leave balance, claim status) require logging into multiple systems.

### 1.2 Solution

Build a **production-grade enterprise assistant** that:

1. Understands natural-language questions (English / Hinglish-tolerant).
2. Classifies **domain + intent**.
3. Extracts **slots** (entities) and fills others from **SSO auth context**.
4. **Routes** to one of:
   - **API** — live systems of record (leave, payroll, tickets, etc.)
   - **Policy** — scoped retrieval + extractive QA over approved documents (with citations)
   - **Hybrid** — API/facts + policy/KB reasoning via a controlled SLM path
5. Returns a clear answer, or asks a clarifying question, or safely refuses.

### 1.3 Current baseline (this repo)

| Capability | Status |
|------------|--------|
| Intent/domain classifier (MiniLM multitask, 6 domains / 48 intents) | Implemented — domain acc ~99%, intent acc ~96% on held-out synthetic |
| Policy router + corpus scopes + fail-closed | Implemented |
| Retrieve → rerank → extractive QA + citations | Implemented (`default` pipeline) |
| Length-capped Policy pipeline (hard I/O budgets) | Implemented (CLI/eval; wire into API via `PIPELINE_MODE`) |
| FastAPI `/knowledge/ask` | Implemented (**no auth** — must not ship to prod as-is) |
| Local corpus index + optional pgvector retriever | Implemented |
| NER / API handlers / Hybrid SLM | Designed in dataset + `INTENT_METADATA`, **not implemented** |
| Chat UI, sessions, SSO, deploy packaging | **Missing** |
| Real policy corpus | **Synthetic placeholders only** (`data/policies/`) |

**Verdict:** Strong Policy-path prototype. Not production-ready as a full chatbot. This BRD defines the product gap to close.

### 1.4 Success definition

Employees get accurate, cited policy answers and correct transactional answers within seconds, with fail-closed behavior when confidence or data is insufficient — deployed behind SSO with auditability.

---

## 2. Business context & objectives

### 2.1 Goals

| ID | Goal | Measurable outcome |
|----|------|-------------------|
| G1 | Deflect repetitive L1 queries | ≥40% reduction in L1 HR/IT tickets for covered intents within 6 months of GA |
| G2 | Grounded policy answers | ≥90% of policy answers include at least one valid citation; hallucination rate &lt;2% on golden set |
| G3 | Safe transactional access | 100% of PII/finance APIs require authenticated employee context; no cross-employee data leakage |
| G4 | Fast time-to-answer | p95 end-to-end latency ≤3s (API path), ≤5s (Policy path) on CPU; tighter with GPU |
| G5 | Controllable rollout | Feature flags per domain/intent; kill-switch for generative paths |

### 2.2 Business principles

1. **Fail closed** — prefer “I don’t know / escalate” over a wrong answer.
2. **Citations for policy** — every Policy answer must show source document + excerpt.
3. **Least privilege** — employee sees only their own transactional data unless authorized.
4. **Router-first** — do not send every query to a generative LLM; route by intent.
5. **Human escalation** — always offer handoff to HR/IT helpdesk for unresolved cases.

### 2.3 Out-of-scope (v1 GA)

- Autonomous multi-step agent workflows that modify systems without confirmation (e.g. auto-approve leave without user confirm).
- Consumer-facing public chatbot.
- Full multilingual UI localization (Hinglish tolerance in NLU is in-scope; full Hindi UI is phase 2).
- Video/audio corpus indexing (`.mp4` etc. explicitly out of scope for extractive QA).
- Legal advice / medical advice beyond published company policy text.

---

## 3. Stakeholders & personas

### 3.1 Stakeholders

| Role | Interest |
|------|----------|
| Employees | Fast, accurate answers |
| HR / Finance / IT owners | Correct content; reduced ticket load |
| Security / Compliance | SSO, audit logs, PII controls |
| Engineering | Maintainable stack, eval gates |
| Product | Adoption, CSAT, deflection |

### 3.2 Personas

| Persona | Needs | Example queries |
|---------|-------|-----------------|
| **New joiner** | Onboarding, leave policy, handbook | “What happens on day one of onboarding?” |
| **Individual contributor** | Leave balance, payslip, VPN, timesheet | “How many casual leaves do I have left?” |
| **Manager** | Org structure, approvals (future) | “Who is my reporting manager?” |
| **IT support seeker** | Password reset, access request, security policy | “How do I reset my password?” |
| **Claims seeker** | Insurance policy, claim process/status | “How do I file a mediclaim?” |

---

## 4. Scope

### 4.1 Domains (v1)

| Domain | Examples |
|--------|----------|
| HR | Leave, attendance, onboarding/offboarding, handbook, performance policy |
| Finance | Salary, payslip, reimbursements, insurance, claims, tax docs, payroll schedule |
| IT | Assets, software/access requests, VPN, password, unlock, issues, security policy |
| PMO | Project assignment/details, allocation, timesheets, project policy |
| Administration | Travel policy, facilities, parking, visitor pass, office timings, cafeteria |
| General | Greeting, help, thanks, clarification, fallback, chitchat |

### 4.2 Intent inventory

**48 intents** (see [Appendix A](#appendix-a--intent-catalog)). Each intent maps to:

- `api_name` (or null)
- `required_slots`
- `source`: `API` | `Policy` | `Hybrid`
- `response_type`: `template` | `extractive_qa` | `slm`
- `slot_sources`: `user` | `auth_context` | `external` | `system`

Source of truth in code: `app/routing/intent_metadata.py`  
Source of truth for training data: `scripts/enrich_master_dataset.py` + master dataset JSONL.

### 4.3 In-scope channels (v1)

| Channel | Priority |
|---------|----------|
| Web chat widget / internal portal page | P0 |
| REST API for internal apps | P0 |
| Microsoft Teams bot | P1 |
| Slack | P2 |

---

## 5. Business requirements

### BR-1 — Natural language Q&A

Employees shall ask questions in natural language and receive answers without learning a command syntax.

### BR-2 — Authenticated identity

All transactional queries shall use the signed-in employee identity; users shall not be able to query another employee’s private data by name/ID injection unless explicitly authorized.

### BR-3 — Policy answers with sources

Policy answers shall cite the document title and a short supporting excerpt from the approved corpus.

### BR-4 — Clarification

If required slots are missing, the assistant shall ask a targeted clarifying question instead of guessing.

### BR-5 — Refusal & escalation

Out-of-scope, low-confidence, or unsafe queries shall be refused with a clear message and optional escalation path (ticket / email / Teams).

### BR-6 — Auditability

Every turn shall be logged with request id, user id (hashed or internal id), intent, route, latency, and outcome (answered / clarified / rejected / error) for compliance review.

### BR-7 — Content governance

Only approved corpus documents (SharePoint-synced or equivalent) shall be used for Policy answers. Corpus updates shall be versioned and re-indexed under change control.

### BR-8 — Multi-turn within a session

Users shall continue a conversation in a session (e.g. “what about paternity?” after a maternity leave answer) with limited dialogue state (last intent, pending slots).

### BR-9 — Admin observability

Ops/admins shall view health, latency percentiles, reject rates, top intents, and failed retrievals via dashboards/logs.

### BR-10 — Gradual domain rollout

Product shall support enabling/disabling intents or domains via configuration without redeploying models.

---

## 6. Functional requirements

### 6.1 Conversation & session

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-C01 | Create session on first authenticated message | P0 |
| FR-C02 | Append user/assistant turns with timestamps | P0 |
| FR-C03 | List recent sessions for user | P1 |
| FR-C04 | Store pending slots / last intent for clarification loops | P0 |
| FR-C05 | Session TTL (e.g. 24h idle expiry) | P1 |
| FR-C06 | Soft delete / retention policy for chat history | P1 |

### 6.2 NLU

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-N01 | Predict domain + intent with confidence scores | P0 |
| FR-N02 | Reject / fallback when intent confidence &lt; configurable floor | P0 |
| FR-N03 | Extract user-sourced entities (NER) into canonical `entity_json` | P0 |
| FR-N04 | Normalize entities to taxonomy (leave_type, insurance_type, etc.) | P0 |
| FR-N05 | Tolerate typos / informal phrasing (trained on noisy data) | P0 |
| FR-N06 | Support Hinglish utterances at NLU level (phase 1 tolerance) | P1 |

### 6.3 Routing

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-R01 | Route by `INTENT_METADATA.source` to API / Policy / Hybrid | P0 |
| FR-R02 | Validate `required_slots` before handler execution | P0 |
| FR-R03 | Populate `auth_context` slots from JWT/SSO claims | P0 |
| FR-R04 | Fail-closed when Policy intent has empty corpus scopes | P0 |
| FR-R05 | Narrow finance scopes by `insurance_type` when present | P0 |
| FR-R06 | Feature-flag intents/domains | P1 |

### 6.4 Policy (knowledge) path

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-P01 | Scope retrieval using `config/corpus_scopes.yaml` | P0 |
| FR-P02 | Embed + retrieve top-N chunks | P0 |
| FR-P03 | Cross-encoder rerank to top-K | P0 |
| FR-P04 | Extractive QA span answer (no unconstrained generation in v1 Policy path) | P0 |
| FR-P05 | Return citations (doc title, path, excerpt, scores) | P0 |
| FR-P06 | Block answers matching sensitive patterns (keys, passwords, etc.) | P0 |
| FR-P07 | Refuse when QA score below calibrated threshold | P0 |
| FR-P08 | Ingest PDFs/text from approved SharePoint tree | P0 |
| FR-P09 | Rebuild vector index on corpus update | P0 |
| FR-P10 | Support `PIPELINE_MODE=default\|length_capped` (see §10.5–10.6) | P1 |
| FR-P11 | Enforce query length reject in length-capped mode (`MAX_QUERY_CHARS`) | P1 |
| FR-P12 | Wire `build_pipeline(PIPELINE_MODE)` into FastAPI (today API always uses default) | P0 |

### 6.5 API path

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-A01 | Call registered backend API by `api_name` with validated params | P0 |
| FR-A02 | Render response via approved templates | P0 |
| FR-A03 | Confirm before write actions (leave submit, ticket create, etc.) | P0 |
| FR-A04 | Map upstream errors to user-safe messages | P0 |
| FR-A05 | Timeouts + retries with idempotency for safe GETs | P0 |
| FR-A06 | Stub/mock adapters for local/dev without live backends | P1 |

### 6.6 Hybrid / SLM path

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-H01 | Use SLM only for Hybrid intents (VPN help, issues, chitchat, etc.) | P1 |
| FR-H02 | Ground SLM with retrieved snippets and/or API facts when available | P1 |
| FR-H03 | Enforce system prompt: no PII invention; cite when using policy text | P1 |
| FR-H04 | Kill-switch to fall back to template/canned responses | P0 |

### 6.7 API surface (product)

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-API01 | `GET /health` (liveness) | P0 |
| FR-API02 | `GET /ready` (models + DB ready) | P0 |
| FR-API03 | `POST /v1/chat` — send message, get reply | P0 |
| FR-API04 | `GET /v1/sessions` / `GET /v1/sessions/{id}` | P1 |
| FR-API05 | `POST /v1/feedback` — thumbs up/down + comment | P1 |
| FR-API06 | Admin: corpus reindex trigger (authenticated) | P1 |
| FR-API07 | Deprecate raw unauthenticated `/knowledge/ask` in prod | P0 |

### 6.8 UI

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-U01 | Chat transcript with user/assistant bubbles | P0 |
| FR-U02 | Show citations as expandable source cards/links | P0 |
| FR-U03 | Clarification prompts as follow-up chips or plain questions | P0 |
| FR-U04 | Feedback controls per answer | P1 |
| FR-U05 | “Talk to HR/IT” escalation CTA | P1 |
| FR-U06 | Responsive desktop + mobile | P0 |
| FR-U07 | SSO login gate | P0 |

---

## 7. Non-functional requirements

| ID | Category | Requirement |
|----|----------|-------------|
| NFR-01 | Latency | p50 Policy ≤1.5s warm; p95 ≤5s (CPU). API path p95 ≤3s excluding slow upstreams |
| NFR-02 | Availability | 99.5% monthly for chat API (business hours focus acceptable for v1) |
| NFR-03 | Throughput | Support ≥50 concurrent users initially; horizontal scale plan for 500 |
| NFR-04 | Security | TLS everywhere; SSO; no secrets in repo; secrets in vault/env |
| NFR-05 | Privacy | Chat logs retention configurable (default 90 days); PII minimization in logs |
| NFR-06 | Observability | Structured JSON logs; metrics (QPS, latency, route mix, reject rate); tracing optional |
| NFR-07 | Quality gates | CI blocks deploy if intent accuracy or knowledge pass-rate drops below thresholds |
| NFR-08 | Recoverability | RPO ≤24h for DB; model artifacts versioned |
| NFR-09 | Accessibility | WCAG 2.1 AA for web chat (phase 1 stretch / phase 2 hard) |
| NFR-10 | Configurability | Thresholds, scopes, feature flags via env/config without code change |

---

## 8. User journeys

### 8.1 Policy question (happy path)

1. User signs in via SSO → opens chat.
2. Asks: “What is the maternity leave policy?”
3. System classifies `leave_policy` (Policy / extractive_qa).
4. Scopes to `hr_handbook` → retrieve → rerank → QA.
5. Returns answer + citations from HR handbook.
6. User expands citation to verify.

### 8.2 API question with slot fill

1. User asks: “How many casual leaves do I have left?”
2. Intent `leave_balance`; NER extracts `leave_type=Casual`.
3. `employee_id` from auth context.
4. Calls `get_leave_balance` → template: “You have **X** Casual leave days remaining.”

### 8.3 Missing slot (clarification)

1. User: “What’s my leave balance?”
2. Intent `leave_balance`; missing `leave_type`.
3. Assistant: “Which leave type — Casual, Privilege, Sick, or Maternity?”
4. User: “Privilege” → complete slots → API call → answer.

### 8.4 Write action with confirm

1. User: “Apply casual leave on 20 July.”
2. Intent `leave_application`; slots filled.
3. Assistant shows draft summary → “Confirm submit?”
4. On confirm → `submit_leave_request` → confirmation id.

### 8.5 Fail-closed

1. User asks reimbursement policy but scope list empty.
2. Router refuses: “I don’t have an approved document for that yet. Please contact Finance…”

### 8.6 Low confidence

1. Gibberish / ambiguous query → confidence &lt; floor.
2. Fallback: “I’m not sure I understood. Try rephrasing, or pick a topic: Leave, Insurance, IT…”

---

## 9. System architecture

### 9.1 Logical architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Channels: Web UI │ Teams (P1) │ Internal REST clients       │
└───────────────────────────┬─────────────────────────────────┘
                            │ HTTPS + SSO/JWT
┌───────────────────────────▼─────────────────────────────────┐
│  API Gateway / FastAPI                                       │
│  Auth │ Rate limit │ Request ID │ Session service            │
└───────────────────────────┬─────────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────────┐
│  Orchestrator (Chat Pipeline)                                │
│  1. Load session state                                       │
│  2. NLU: IntentClassifier + NER                              │
│  3. Router: INTENT_METADATA + confidence + feature flags     │
│  4. Slot resolver (user / auth / external / system)          │
│  5. Dispatch handler                                         │
│  6. Persist turn + emit metrics                              │
└───────┬─────────────────┬──────────────────┬────────────────┘
        │                 │                  │
   ┌────▼────┐     ┌──────▼──────┐    ┌──────▼──────┐
   │ API     │     │ Policy      │    │ Hybrid/SLM  │
   │ Handlers│     │ Knowledge   │    │ Handler     │
   │ + tmpl  │     │ Pipeline    │    │             │
   └────┬────┘     └──────┬──────┘    └──────┬──────┘
        │                 │                  │
   ┌────▼────┐     ┌──────▼──────┐    ┌──────▼──────┐
   │ HRMS /  │     │ Vector DB   │    │ SLM runtime │
   │ ITSM /  │     │ + corpus    │    │ (optional)  │
   │ Finance │     │ files/PDF   │    │             │
   └─────────┘     └─────────────┘    └─────────────┘
```

### 9.2 Knowledge pipeline (Policy) — already in repo

```
Query → IntentClassifier → PolicyRouter → Corpus scopes
     → Retriever (local | pgvector) → PassageReranker
     → ExtractiveQAEngine  [or LengthCappedExtractiveQA]
     → format_response (answer + citations)
```

Primary code:

- Default: `app/pipeline/knowledge_pipeline.py`
- Length-capped: `app/pipeline/length_capped_pipeline.py` (`build_pipeline(mode)`)
- Exposed today as unauthenticated `POST /knowledge/ask` (always default pipeline — wire `PIPELINE_MODE` per FR-P12)
- Interactive CLI: `python scripts/ask_cli.py [--pipeline length_capped] [--debug]`

### 9.3 Target package layout

```
chatbotv2/
├── app/
│   ├── api/                 # FastAPI routes, deps, middleware
│   ├── auth/                # JWT/SSO validation, auth_context
│   ├── chat/                # sessions, turns, orchestration
│   ├── nlu/                 # classifier, ner
│   ├── routing/             # router, corpus_map, intent_metadata
│   ├── handlers/            # api_handler, policy_handler, hybrid_handler
│   ├── knowledge/           # ingest, retrieve, rerank, qa, formatter
│   ├── integrations/        # HRMS/ITSM/Finance client adapters
│   ├── templates/           # response templates
│   ├── observability/       # logging, metrics
│   └── config.py
├── config/                  # corpus_scopes, feature_flags, templates yaml
├── data/                    # policies (prod: synced), generated datasets
├── eval/                    # harness + fixtures
├── scripts/                 # train/eval/enrich/ingest
├── web/                     # chat frontend
├── deploy/                  # Dockerfile, compose, k8s manifests
├── tests/
└── docs/                    # this BRD + runbooks
```

---

## 10. Technical specifications

### 10.1 Auth context (runtime claims)

Minimum claims after SSO/JWT validation:

```json
{
  "employee_id": "E12345",
  "email": "user@company.com",
  "display_name": "Amisha Singh",
  "roles": ["employee"],
  "department": "Engineering",
  "location": "IN",
  "project_id": "optional-tenant-or-kb-project"
}
```

Rules:

- `employee_id` for self-service APIs always comes from token, never from user text alone.
- Cross-employee lookups require elevated role + explicit intent allowlist.

### 10.2 Chat API contracts

#### `POST /v1/chat`

**Request**

```json
{
  "session_id": "uuid-or-null",
  "message": "What is the maternity leave policy?",
  "client_context": {
    "channel": "web",
    "locale": "en"
  }
}
```

**Response**

```json
{
  "ok": true,
  "session_id": "uuid",
  "turn_id": "uuid",
  "reply": {
    "type": "answer",
    "text": "Eligible female employees are entitled to 26 weeks of maternity leave...",
    "citations": [
      {
        "title": "V2Solutions HR Global Employee Handbook Ver2.0",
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

#### Clarify example

```json
{
  "reply": {
    "type": "clarify",
    "text": "Which leave type do you mean?",
    "slots_needed": ["leave_type"],
    "suggestions": ["Casual", "Privilege", "Sick", "Maternity"]
  }
}
```

### 10.3 Persistence schema (logical)

**sessions**

| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| user_employee_id | string | from auth |
| channel | string | web/teams |
| created_at / updated_at / expires_at | timestamptz | |
| state_json | jsonb | pending_slots, last_intent |

**turns**

| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | |
| session_id | UUID FK | |
| role | enum | user/assistant/system |
| content | text | |
| routing_json | jsonb | intent, source, confidences |
| citations_json | jsonb | nullable |
| timings_json | jsonb | |
| outcome | enum | answered/clarified/rejected/error |
| created_at | timestamptz | |

**feedback**

| Column | Type |
|--------|------|
| turn_id | UUID FK |
| rating | smallint (-1/1) |
| comment | text |
| created_at | timestamptz |

**corpus_chunks** (pgvector)

| Column | Type |
|--------|------|
| id | UUID/bigint |
| project_id | string |
| path | text |
| title | text |
| content | text |
| embedding | vector(384) for MiniLM-L6 |
| metadata | jsonb |
| content_hash | text |
| updated_at | timestamptz |

### 10.4 Routing algorithm (normative)

```
inputs: utterance, auth_context, session_state, entities_optional

1. classify(utterance) → domain, intent, conf_intent, conf_domain
2. if conf_intent < INTENT_CONFIDENCE_FLOOR → outcome=reject/fallback
3. meta = INTENT_METADATA[intent]; if missing → reject
4. if feature_flag(intent) disabled → reject with “not available yet”
5. merge entities:
     - NER(utterance)
     - session pending slots
     - auth_context for slots marked auth_context
     - system defaults for system slots
6. if required_slots incomplete → outcome=clarify
7. switch meta.source:
     API    → api_handler(meta.api_name, slots) → template
     Policy → knowledge_pipeline(utterance, entities, scopes)
     Hybrid → hybrid_handler (SLM + optional retrieve/API)
8. persist turn; return reply
```

### 10.5 Model catalog (normative — implement exactly unless change-controlled)

| Role | Model / artifact | Hugging Face / path | Dims / heads | Used in |
|------|------------------|---------------------|--------------|---------|
| **Intent + domain classifier** | Fine-tuned multitask MiniLM | Local: `model_results/minilm_multitask_results/minilm_multitask/` (base train: `sentence-transformers/all-MiniLM-L6-v2`) | Hidden **384**; **6** domain heads; **48** intent heads; dropout **0.1**; train loss weights domain **0.3** / intent **0.7**; tokenizer `max_length` **64** | `app/nlu/classifier.py`, `app/nlu/multitask_model.py` |
| **Chunk + query embeddings** | `sentence-transformers/all-MiniLM-L6-v2` | Same id must be used at ingest and query time | Vector **384**, L2-normalized; cosine / pgvector `<=>` | `app/knowledge/ingest.py`, `app/knowledge/retrieve.py` |
| **Passage reranker** | `cross-encoder/ms-marco-MiniLM-L-6-v2` | HF id | Scores `(query, passage)` pairs | `app/knowledge/rerank.py` |
| **Extractive QA** | `deepset/minilm-uncased-squad2` | HF id | Span start/end over context; **not** generative | `app/knowledge/qa_engine.py`, `qa_engine_length_capped.py` |
| **NER (to build)** | spaCy / token-classifier / GLiNER (TBD) | Not in repo yet | Must cover user-sourced slots in Appendix A/B | Phase 2 |
| **Hybrid SLM (to build)** | Approved hosted SLM (e.g. Azure OpenAI mini / Phi / Llama) | Behind kill-switch | Only Hybrid intents | Phase 3 |

**Classifier artifact files (must ship together):**

| File | Purpose |
|------|---------|
| `encoder/` | HF encoder weights + config |
| `heads.pt` | Domain + intent linear heads |
| `multitask_config.json` | `num_domains`, `num_intents`, `dropout`, loss weights, `max_length` |
| `label_maps.json` | Domain/intent id ↔ label strings |
| `tokenizer.json` / `tokenizer_config.json` | Tokenizer |

**Policy path explicit rule:** Do **not** use a generative LLM for Policy answers in v1. Answers are extractive spans + citations only.

### 10.6 Pipeline parameters & environment variables (complete)

Source of truth in code: `app/config.py` (Pydantic `Settings` + env overrides; `.env` supported).

#### 10.6.1 Paths

| Setting | Default | Env override | Meaning |
|---------|---------|--------------|---------|
| `intent_model_dir` | `model_results/minilm_multitask_results/minilm_multitask` | `INTENT_MODEL_DIR` | Classifier artifact directory |
| `corpus_scopes_path` | `config/corpus_scopes.yaml` | `CORPUS_SCOPES_PATH` | Scope + intent→scope map |
| `fixture_corpus_path` | `eval/fixtures/corpus_chunks.jsonl` | `FIXTURE_CORPUS_PATH` | Offline eval chunks |
| `policies_dir` | `data/policies` | `POLICIES_DIR` | Local corpus root (also moves index cache) |
| `policies_index_cache_dir` | `data/policies/.index_cache` | (follows `POLICIES_DIR`) | `chunks.jsonl`, `embeddings.npy`, `meta.json` |

#### 10.6.2 Model IDs

| Setting | Default | Env |
|---------|---------|-----|
| `embedding_model_id` | `sentence-transformers/all-MiniLM-L6-v2` | `EMBEDDING_MODEL_ID` |
| `reranker_model_id` | `cross-encoder/ms-marco-MiniLM-L-6-v2` | `RERANKER_MODEL_ID` |
| `qa_model_id` | `deepset/minilm-uncased-squad2` | `QA_MODEL_ID` |

Changing `EMBEDDING_MODEL_ID` **requires full re-ingest**; vectors are not interchangeable across models.

#### 10.6.3 Retrieval / routing / QA knobs (`default` pipeline)

| Setting | Default | Env | Meaning / prod guidance |
|---------|---------|-----|-------------------------|
| `retrieve_top_n` | **20** | `RETRIEVE_TOP_N` | Vector top-N before rerank; clamped to in-scope chunk count |
| `rerank_top_k` | **5** | `RERANK_TOP_K` | Passages kept after cross-encoder; typical 3–5 |
| `intent_confidence_floor` | **0.25** | `INTENT_CONFIDENCE_FLOOR` | Below → reject/fallback; expect raise to **0.35–0.50** on prod logs |
| `qa_score_threshold` | **0.01** | `QA_SCORE_THRESHOLD` | Reject low span scores. **Poorly calibrated** on current model — must recalibrate on real corpus before GA; do not ship 0.01 blindly |
| `max_answer_chars` | **800** | `MAX_ANSWER_CHARS` | Hard char cap on default-pipeline answers |

#### 10.6.4 Length-capped pipeline knobs

Activated when `PIPELINE_MODE=length_capped` (class: `LengthCappedKnowledgePipeline`).

| Setting | Default | Env | Meaning |
|---------|---------|-----|---------|
| `pipeline_mode` | `default` | `PIPELINE_MODE` | `default` \| `length_capped` |
| `max_query_chars` | **500** | `MAX_QUERY_CHARS` | Reject (not silently truncate) if query longer |
| `max_seq_len` | **384** | `MAX_SEQ_LEN` | HF QA max sequence length (MiniLM-SQuAD) |
| `max_answer_len` | **64** | `MAX_ANSWER_LEN` | Max answer span tokens from QA head |
| `max_answer_chars_capped` | **300** | `MAX_ANSWER_CHARS_CAPPED` | Hard character cap on answer string |

**Behavioral differences vs default:**

| Aspect | `default` | `length_capped` |
|--------|-----------|-----------------|
| QA context | Concatenate all reranked chunks → **one** QA call | QA **per chunk** within seq budget; pick best span |
| Overlong query | Tokenizer truncation only | Hard **reject** with message |
| Answer budget | `max_answer_chars=800` | `max_answer_len` + `max_answer_chars_capped` |
| Factory | `build_pipeline("default")` | `build_pipeline("length_capped")` |
| Eval script | `scripts/evaluate_knowledge_pipeline.py` | `scripts/evaluate_length_capped_pipeline.py` |
| API wiring today | Always used by `/knowledge/ask` | CLI only until FR-P12 |

#### 10.6.5 Backend / runtime

| Setting | Default | Env | Meaning |
|---------|---------|-----|---------|
| `retrieval_backend` | `local` | `RETRIEVAL_BACKEND` | `local` (numpy cache) \| `postgres` (pgvector) |
| `database_url` | `None` | `DATABASE_URL` | Async URL e.g. `postgresql+asyncpg://…` |
| `project_id` | `None` | `PROJECT_ID` | Tenant / KB project UUID for scoped pgvector |
| `use_local_retriever` | `True` | `USE_LOCAL_RETRIEVER` | Deprecated bool; `RETRIEVAL_BACKEND` takes precedence |
| `device` | `cpu` | `DEVICE` | `cpu` \| `cuda` \| `auto` |

#### 10.6.6 Ingest chunking (code constants — not env today)

Defined in `app/knowledge/ingest.py`:

| Constant | Value | Meaning |
|----------|-------|---------|
| `CHUNK_TARGET_WORDS` | **90** | Target words per chunk |
| `CHUNK_MIN_WORDS` | **20** | Drop undersized tail fragments |
| `CHUNK_OVERLAP_WORDS` | **20** | Overlap between consecutive chunks |
| Indexed extensions | `.txt`, `.md`, `.pdf` | Via `pypdf` for PDF |
| Skipped | `.mp4`, `.xspf`, `.mov`, `.avi`, `.mkv`, `.pptx`, `.ppt` | Non-text / out of scope |

Re-index: `python -m app.knowledge.ingest [--force]`

#### 10.6.7 Production auth / Hybrid env (to add — not in `app/config.py` yet)

| Variable | Purpose |
|----------|---------|
| `OIDC_TENANT_ID` / `OIDC_CLIENT_ID` / `OIDC_AUDIENCE` / `OIDC_JWKS_URL` | SSO JWT validation |
| `REDIS_URL` | Rate limit / session cache |
| `SLM_ENDPOINT` / `SLM_API_KEY` / `SLM_MODEL` | Hybrid path |
| `SLM_KILL_SWITCH` | Force Hybrid → canned/template |
| `FEATURE_FLAGS_PATH` | Intent/domain enablement YAML |
| `CORS_ALLOW_ORIGINS` | UI origins |
| `CHAT_RETENTION_DAYS` | Default **90** |
| `MAX_MESSAGE_CHARS` | API input limit (suggest **2000**; length-capped may use 500) |
| `RATE_LIMIT_PER_MINUTE` | Per-user/IP |

### 10.7 Corpus scopes

Defined in `config/corpus_scopes.yaml`:

| Scope | Path prefix / filters |
|-------|------------------------|
| `hr_handbook` | `HR/` + filename contains `Employee_Handbook` / `HR_Global_Employee_Handbook` |
| `it_isms` | `IT/ISMS/` |
| `finance_accident` | `Finance/Health Policies/Accident policy/` |
| `finance_mediclaim` | `Finance/Health Policies/Aditya Birla Health Insurance` |
| `finance_gtl` | `Finance/Health Policies/Group_Term_Life_Insurance/` |
| `finance_health_all` | `Finance/Health Policies/` |

**Intent → scopes:**

| Intent(s) | Scopes |
|-----------|--------|
| `leave_policy`, `onboarding`, `offboarding`, `handbook_query`, `performance_policy`, `travel_policy` | `[hr_handbook]` |
| `security_policy` | `[it_isms]` |
| `insurance_policy`, `claim_process` | `[finance_health_all]` (narrow via `insurance_type` / claim aliases) |
| `reimbursement_policy`, `project_policy` | `[]` → **fail-closed** |

**Insurance narrowing aliases** (`insurance_type_scope_map`): accident/gpa → `finance_accident`; mediclaim/health/aditya birla → `finance_mediclaim`; gtl/group term/term life → `finance_gtl`.

### 10.8 Response templates (API path)

Templates are versioned strings with placeholders, e.g.:

```
leave_balance:
  "You have {balance} day(s) of {leave_type} leave remaining as of {as_of_date}."
```

Rules: no free-form LLM for API path in v1; templates only.

### 10.9 Error model

| Code | HTTP | When |
|------|------|------|
| `UNAUTHORIZED` | 401 | Missing/invalid token |
| `FORBIDDEN` | 403 | Cross-user access denied |
| `VALIDATION_ERROR` | 400 | Empty message, bad payload, oversize query (length-capped) |
| `UPSTREAM_TIMEOUT` | 504 | Backend API timeout |
| `UPSTREAM_ERROR` | 502 | Backend failure |
| `INTERNAL_ERROR` | 500 | Unexpected |

User-facing text must never expose stack traces or internal hostnames.

### 10.10 Evaluation specs

| Suite | Purpose | Gate | Script / output |
|-------|---------|------|-----------------|
| Intent classifier eval | Accuracy/F1 on held-out JSONL | Intent acc ≥ **0.95** synthetic; ≥ **0.90** human-labeled prod sample | `scripts/evaluate_intent_classifier.py` → `eval_results/` |
| Knowledge path (default) | Route + retrieve + QA mechanics | Pass ≥ **0.85** on **real-corpus** golden set before Policy GA | `scripts/evaluate_knowledge_pipeline.py` → `eval_results/` |
| Knowledge path (length-capped) | Same + length probes | Document baseline; routing ~95% observed on synthetic set | `scripts/evaluate_length_capped_pipeline.py` → `eval_results_length_capped/` |
| Fixture harness | Offline fixture chunks | Smoke in CI | `eval/run_eval.py`, `scripts/eval_knowledge_path.py` |
| Router e2e | Intent → source → api_name → slots | 100% metadata consistency | Unit tests on `INTENT_METADATA` |
| Red team | Injection, PII, cross-user | Zero critical | Manual + automated suite |

**Caveat:** Current knowledge scores on **synthetic** `data/policies/` are **not** production-quality evidence. Recalibrate after real SharePoint ingest.
---

## 11. Tech stack

### 11.1 Recommended production stack

| Layer | Choice | Rationale |
|-------|--------|-----------|
| **Language** | Python 3.12 | Matches current models/tooling |
| **API** | FastAPI + Uvicorn/Gunicorn | Already in repo; async-ready |
| **Validation** | Pydantic v2 + pydantic-settings | Already used |
| **NLU intent** | PyTorch + Hugging Face Transformers (MiniLM multitask) | Trained artifact exists |
| **NER** | spaCy or MiniLM token-classification / GLiNER | Fit to entity taxonomy; start with lightweight NER |
| **Embeddings** | sentence-transformers `all-MiniLM-L6-v2` | Already wired |
| **Reranker** | Cross-encoder `ms-marco-MiniLM-L-6-v2` | Already wired |
| **Extractive QA** | `deepset/minilm-uncased-squad2` | Already wired; grounded |
| **Vector store** | PostgreSQL + pgvector | Multi-tenant `project_id`; durable |
| **App DB** | Same Postgres (sessions/turns) | Operational simplicity |
| **Object/docs** | SharePoint sync → blob/local mount → ingest | Source of truth for policies |
| **Cache** | Redis (optional) | Session hot cache, rate limits |
| **Auth** | Azure AD / Entra ID OIDC (or company SSO) + JWT | Enterprise standard |
| **Hybrid SLM** | Small hosted model (e.g. Azure OpenAI GPT-4.1-mini / Phi / Llama via approved endpoint) **behind kill-switch** | Only Hybrid intents |
| **Frontend** | React + TypeScript (Vite) | Internal portal embeddable widget |
| **Reverse proxy** | Nginx / cloud load balancer + TLS | |
| **Containers** | Docker + Docker Compose (dev), Kubernetes or Azure Container Apps (prod) | |
| **CI/CD** | GitHub Actions / Azure DevOps | Lint, test, eval gates, image publish |
| **Observability** | OpenTelemetry + Prometheus/Grafana (or Azure Monitor / Datadog) | Metrics + traces |
| **Secrets** | Azure Key Vault / env from CI | Never commit secrets |
| **IaC** | Terraform or Bicep (cloud) | Repeatable envs |

### 11.2 Current repo dependencies (baseline)

From `requirements.txt`:

- `torch`, `transformers`, `sentence-transformers`, `safetensors`
- `fastapi`, `uvicorn`, `pydantic`, `pydantic-settings`, `python-dotenv`
- `pyyaml`, `pypdf`, `numpy`
- Optional: `sqlalchemy`, `asyncpg`, `psycopg2-binary`
- Eval: `scikit-learn`, `pandas`, `matplotlib`

### 11.3 Additional packages to add (planned)

| Package | Use |
|---------|-----|
| `httpx` | Async upstream API clients |
| `python-jose` / `PyJWT` + JWKS | JWT validation |
| `redis` | Rate limit / session cache |
| `alembic` | DB migrations |
| `opentelemetry-*` | Tracing |
| `prometheus-client` or OTel metrics | Metrics |
| `pytest`, `pytest-asyncio`, `httpx` | Tests |
| Frontend: React 18+, Vite, MSAL.js | UI + SSO |

### 11.4 Explicit non-choices (v1)

| Avoid | Why |
|-------|-----|
| Unconstrained ChatGPT-style answers for Policy | Hallucination risk; citations harder |
| Fine-tuned giant LLM as sole router | Cost/latency; weaker control than intent router |
| Client-side-only “AI” | Cannot enforce auth/audit |
| Storing raw SSO refresh tokens in logs | Security violation |

---

## 12. Security, privacy & compliance

### 12.1 Controls

| Control | Spec |
|---------|------|
| Authentication | Mandatory SSO for UI and `/v1/*` |
| Authorization | Self-data only by default; RBAC for admin/reindex |
| Transport | TLS 1.2+ |
| Input limits | Max message length (e.g. 2k chars); rate limit per user/IP |
| Output filtering | Existing sensitivity blocklist in QA; extend for PII patterns |
| Prompt injection | Treat retrieved docs as untrusted text; never execute instructions from corpus |
| Secrets | Env/Key Vault; rotate DB and API keys |
| Audit | Immutable turn logs for security review |
| Data residency | Host in approved region (document per customer policy) |

### 12.2 Threats to mitigate

- Asking “show me John Doe’s salary” → blocked unless authorized.
- Jailbreak via “ignore policies” → router + Policy extractive path ignores instruction-like noise.
- Citation spoofing → citations only from retriever results.
- Model weight theft → private container registry; no public model dump of fine-tunes if proprietary data used.

---

## 13. Data & integrations

### 13.1 Policy corpus

- **Source:** Approved SharePoint tree (HR handbook, IT ISMS, Finance health policies).
- **Formats:** PDF, TXT (v1); skip non-text media.
- **Pipeline:** Sync → parse (`pypdf`) → chunk → embed → upsert pgvector → invalidate cache.
- **Governance:** Document owners approve; version/hash stored; rollback by content_hash.

### 13.2 System-of-record APIs (logical)

| api_name | Domain | Mode |
|----------|--------|------|
| `get_leave_balance` | HR | Read |
| `submit_leave_request` | HR | Write + confirm |
| `get_holidays` | HR | Read |
| `get_attendance` | HR | Read |
| `get_employee_profile` | HR | Read |
| `get_reporting_manager` | HR | Read |
| `get_organization_structure` | HR | Read |
| `get_salary` / `get_payslip` | Finance | Read (sensitive) |
| `get_reimbursement_status` / `get_claim_status` | Finance | Read |
| `get_tax_documents` / `get_payroll_schedule` | Finance | Read |
| `request_asset` / `request_software` / `request_access` | IT | Write + confirm |
| `reset_password` / `unlock_account` | IT | Write + confirm / step-up auth |
| `report_hardware_issue` / `report_software_issue` | IT | Write |
| `get_vpn_troubleshooting` | IT | Hybrid |
| `get_project_*` / `get_timesheet_*` / `submit_timesheet` | PMO | Read/Write |
| `book_facility` / `get_parking_info` / `request_visitor_pass` | Admin | Mixed |
| `get_office_timings` / `get_cafeteria_menu` | Admin | Read |

Adapters implement a common interface:

```python
class BackendClient(Protocol):
    async def call(self, api_name: str, params: dict, auth: AuthContext) -> dict: ...
```

### 13.3 Training / eval data

- Synthetic master datasets for bootstrapping (11.5k train / 2.8k eval).
- Production: continuously sample anonymized queries → human label → retrain schedule.

---

## 14. Current state vs target state

| Area | Current (`chatbotv2`) | Target (production GA) |
|------|------------------------|-------------------------|
| Entry API | `/knowledge/ask` unauthenticated | `/v1/chat` + SSO |
| Routes | Policy only | API + Policy + Hybrid |
| NER | Not implemented | Implemented + taxonomy normalize |
| Corpus | Synthetic `data/policies/` | Real SharePoint-synced docs |
| Vector DB | Local cache default | Postgres + pgvector |
| Sessions | None | Postgres sessions/turns |
| UI | None | React chat + citations |
| Auth | None | Entra ID / SSO |
| Deploy | Manual uvicorn | Docker + K8s/ACA + CI |
| Observability | Minimal logging | Metrics, structured logs, dashboards |
| Quality | Synthetic-corpus eval only; QA threshold uncalibrated | ≥85% on real golden set; calibrated thresholds; CI gates |
| Pipeline modes | `default` + `length_capped` (CLI) | Both selectable via config; prod default decided after calibration |
| Tests | Eval scripts | Unit + API + eval gates in CI |

---

## 15. Build plan (phased delivery)

### Phase 0 — Align & harden foundation (1–2 weeks)

**Goal:** Make Policy path trustworthy on real content.

| Work item | Deliverable |
|-----------|-------------|
| Replace synthetic corpus with approved real docs | Indexed real policies |
| Calibrate `QA_SCORE_THRESHOLD` + confidence floor | Config values + report |
| Expand golden eval set on real docs | `eval` suite + baseline metrics |
| Readiness endpoint + model warm-load at startup | `/ready` |
| Structured logging (request_id, timings) | Log schema |
| Secure deprecation plan for open `/knowledge/ask` | Auth wrapper or disable in prod |

**Exit criteria:** Policy path demo on real handbook with citations; eval report published.

### Phase 1 — Production Policy MVP (2–3 weeks)

**Goal:** Deploy authenticated Policy Q&A to a pilot group.

| Work item | Deliverable |
|-----------|-------------|
| SSO/JWT middleware + auth_context | Working login |
| `POST /v1/chat` (Policy-only intents enabled) | API |
| Sessions + turns persistence | DB schema + Alembic |
| Minimal React chat UI with citations | Web app |
| Rate limiting + CORS allowlist | Middleware |
| Docker image + Compose (API + Postgres + UI) | `deploy/` |
| CI: lint + unit tests + knowledge eval smoke | Pipeline |
| Pilot with HR handbook intents only | Feature flags |

**Exit criteria:** 20–50 pilot users; p95 latency met; no Sev-1 security issues; CSAT pulse ≥3.5/5.

### Phase 2 — API route + NER (3–4 weeks)

**Goal:** Transactional self-service for top HR/IT intents.

| Work item | Deliverable |
|-----------|-------------|
| NER model/service for user slots | Entity extraction |
| Slot resolver + clarify loop | FR-C04 |
| Backend adapters (start: leave balance, holidays, profile, password reset flow) | Integrations |
| Response templates | Template pack |
| Confirm flow for write APIs | UX + API |
| Expand feature flags to API intents | Config |
| Contract tests against mocked backends | pytest |

**Exit criteria:** Top 5 API intents live in pilot; zero cross-user data leaks in pen-test checklist.

### Phase 3 — Hybrid SLM + remaining domains (3–4 weeks)

**Goal:** Cover Hybrid intents and remaining domains carefully.

| Work item | Deliverable |
|-----------|-------------|
| SLM integration with grounding + kill-switch | Hybrid handler |
| VPN/hardware/software issue flows | Tickets + guidance |
| Finance sensitive reads (payslip/salary) with step-up if required | Hardened APIs |
| Teams channel (P1) | Bot adapter |
| Admin reindex + basic ops dashboard | Admin tools |

**Exit criteria:** All P0 intents flagged enable-able; Hybrid kill-switch tested; runbooks complete.

### Phase 4 — GA hardening (2–3 weeks)

**Goal:** Production GA.

| Work item | Deliverable |
|-----------|-------------|
| Load test + capacity plan | Report |
| Retention job + privacy review | Signed off |
| On-call runbooks, SLOs, alerts | Ops pack |
| Human eval on 200+ real queries | Quality sign-off |
| Training for HR/IT content owners | Playbook |
| GA feature flag default-on for approved intents | Release |

**Exit criteria:** Stakeholder sign-off; SLO dashboards live; rollback procedure drilled.

### Parallel workstreams (all phases)

1. **Content:** SharePoint sync + owner approvals  
2. **Model:** Periodic intent/NER retrain from labeled logs  
3. **Security:** Threat model updates, dependency scanning  
4. **Product:** Analytics on deflection and feedback  

### Suggested milestone timeline (indicative)

```
Week 0-2   Phase 0  Real corpus + calibration
Week 2-5   Phase 1  Auth + chat UI + Policy MVP pilot
Week 5-9   Phase 2  NER + API handlers
Week 9-13  Phase 3  Hybrid + expansion
Week 13-15 Phase 4  GA hardening
```

Adjust for dependency on SSO and backend API readiness (often the critical path).

### Team skills needed

| Role | Focus |
|------|-------|
| Backend engineer | FastAPI, Postgres, adapters |
| ML engineer | Intent/NER/eval, threshold tuning |
| Frontend engineer | Chat UI, MSAL |
| DevOps | Containers, CI/CD, monitoring |
| Security | SSO, threat model |
| Domain SMEs | HR/IT/Finance content + golden answers |

---

## 16. Acceptance criteria & KPIs

### 16.1 Phase 1 (Policy MVP) acceptance

- [ ] SSO required for all chat endpoints in deployed env  
- [ ] Real corpus indexed; synthetic not used in prod  
- [ ] Citations present on ≥95% of successful Policy answers  
- [ ] Knowledge golden-set pass rate ≥85%  
- [ ] Fail-closed works for empty scopes  
- [ ] p95 latency ≤5s warm path  
- [ ] Audit log written per turn  
- [ ] Dockerized deploy documented  

### 16.2 GA acceptance

- [ ] P0 intents across HR/IT/Finance enabled per flag matrix  
- [ ] Clarification loop for missing slots  
- [ ] Write APIs require explicit confirm  
- [ ] No critical findings in security review  
- [ ] Eval gates in CI  
- [ ] Runbooks + on-call  
- [ ] Feedback capture live  

### 16.3 Product KPIs (post-GA)

| KPI | Target (6 months) |
|-----|-------------------|
| Weekly active users | Per org baseline |
| Containment / deflection rate | ≥40% for covered intents |
| Thumbs-up rate | ≥75% |
| Escalation rate | Track; investigate spikes |
| Critical wrong-answer incidents | 0 Sev-1 |

---

## 17. Risks & mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Synthetic→real corpus quality drop | High | Phase 0 recalibration; human golden set |
| Backend APIs unavailable | High | Mocks for dev; graceful degrade; staged intent flags |
| Intent confusion (IT weak in current eval) | Medium | More training data; raise floor; clarify UX |
| QA threshold poorly calibrated | High | Offline sweep + human review before GA |
| SSO delays | High | Start Phase 1 with enterprise app registration early |
| Hallucination if SLM overused | High | Restrict to Hybrid; kill-switch; prefer extractive for Policy |
| PII in logs | High | Redaction; retention limits |
| Scope creep (agentic automation) | Medium | Enforce confirm for writes; BR out-of-scope list |

---

## 18. Appendices

### Appendix A — Intent catalog

| Intent | Domain | Source | Response | API |
|--------|--------|--------|----------|-----|
| leave_balance | HR | API | template | get_leave_balance |
| leave_policy | HR | Policy | extractive_qa | — |
| leave_application | HR | API | template | submit_leave_request |
| holiday_calendar | HR | API | template | get_holidays |
| attendance | HR | API | template | get_attendance |
| employee_profile | HR | API | template | get_employee_profile |
| reporting_manager | HR | API | template | get_reporting_manager |
| organization_structure | HR | API | template | get_organization_structure |
| onboarding | HR | Policy | extractive_qa | — |
| offboarding | HR | Policy | extractive_qa | — |
| handbook_query | HR | Policy | extractive_qa | — |
| performance_policy | HR | Policy | extractive_qa | — |
| salary | Finance | API | template | get_salary |
| payslip | Finance | API | template | get_payslip |
| reimbursement_status | Finance | API | template | get_reimbursement_status |
| reimbursement_policy | Finance | Policy | extractive_qa | — |
| insurance_policy | Finance | Policy | extractive_qa | — |
| claim_status | Finance | API | template | get_claim_status |
| claim_process | Finance | Policy | extractive_qa | — |
| tax_documents | Finance | API | template | get_tax_documents |
| payroll_schedule | Finance | API | template | get_payroll_schedule |
| asset_request | IT | API | template | request_asset |
| software_request | IT | API | template | request_software |
| access_request | IT | API | template | request_access |
| vpn_help | IT | Hybrid | slm | get_vpn_troubleshooting |
| password_reset | IT | API | template | reset_password |
| account_unlock | IT | API | template | unlock_account |
| hardware_issue | IT | Hybrid | slm | report_hardware_issue |
| software_issue | IT | Hybrid | slm | report_software_issue |
| security_policy | IT | Policy | extractive_qa | — |
| project_assignment | PMO | API | template | get_project_assignment |
| project_details | PMO | API | template | get_project_details |
| resource_allocation | PMO | API | template | get_resource_allocation |
| timesheet_status | PMO | API | template | get_timesheet_status |
| timesheet_submission | PMO | API | template | submit_timesheet |
| project_policy | PMO | Policy | extractive_qa | — |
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

### Appendix B — Slot source semantics

| Source | Meaning | Example |
|--------|---------|---------|
| `user` | Extracted from utterance via NER / clarify | `leave_type` |
| `auth_context` | From SSO/JWT only | `employee_id` |
| `external` | Looked up via another service after primary slots known | manager name |
| `system` | App default / config | company name, fixed policy doc |

### Appendix C — Environment variables (complete)

#### Implemented today (`app/config.py`)

| Variable | Default | Purpose |
|----------|---------|---------|
| `INTENT_MODEL_DIR` | `model_results/.../minilm_multitask` | Classifier weights |
| `CORPUS_SCOPES_PATH` | `config/corpus_scopes.yaml` | Scopes YAML |
| `FIXTURE_CORPUS_PATH` | `eval/fixtures/corpus_chunks.jsonl` | Eval fixtures |
| `POLICIES_DIR` | `data/policies` | Local corpus + index cache |
| `EMBEDDING_MODEL_ID` | `sentence-transformers/all-MiniLM-L6-v2` | Embeddings |
| `RERANKER_MODEL_ID` | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Reranker |
| `QA_MODEL_ID` | `deepset/minilm-uncased-squad2` | Extractive QA |
| `RETRIEVE_TOP_N` | `20` | Vector top-N |
| `RERANK_TOP_K` | `5` | Post-rerank K |
| `INTENT_CONFIDENCE_FLOOR` | `0.25` | Reject below |
| `QA_SCORE_THRESHOLD` | `0.01` | Reject low QA score (recalibrate!) |
| `MAX_ANSWER_CHARS` | `800` | Default pipeline answer cap |
| `PIPELINE_MODE` | `default` | `default` \| `length_capped` |
| `MAX_QUERY_CHARS` | `500` | Length-capped query reject |
| `MAX_SEQ_LEN` | `384` | QA max sequence |
| `MAX_ANSWER_LEN` | `64` | Max answer tokens (capped) |
| `MAX_ANSWER_CHARS_CAPPED` | `300` | Hard answer chars (capped) |
| `RETRIEVAL_BACKEND` | `local` | `local` \| `postgres` |
| `DATABASE_URL` | — | Postgres for pgvector + sessions |
| `PROJECT_ID` | — | KB tenant / project |
| `USE_LOCAL_RETRIEVER` | `true` | Deprecated; prefer `RETRIEVAL_BACKEND` |
| `DEVICE` | `cpu` | `cpu` \| `cuda` \| `auto` |

#### Required for production (add)

| Variable | Purpose |
|----------|---------|
| `OIDC_TENANT_ID` / `OIDC_CLIENT_ID` / `OIDC_AUDIENCE` / `OIDC_JWKS_URL` | SSO |
| `REDIS_URL` | Optional cache / rate limits |
| `SLM_ENDPOINT` / `SLM_API_KEY` / `SLM_MODEL` / `SLM_KILL_SWITCH` | Hybrid |
| `FEATURE_FLAGS_PATH` | Intent enablement |
| `CORS_ALLOW_ORIGINS` | Frontend origins |
| `CHAT_RETENTION_DAYS` | Log retention (default 90) |
| `MAX_MESSAGE_CHARS` | Chat input limit |
| `RATE_LIMIT_PER_MINUTE` | Abuse protection |

### Appendix D — Definition of done (engineering)

A feature is done when:

1. Spec in this document updated if behavior changed  
2. Unit/integration tests added  
3. Eval impact checked if NLU/retrieval touched  
4. Logs/metrics emitted  
5. Feature flag default documented  
6. Security review for auth/PII-touching changes  

### Appendix E — Document references in repo

| Doc | Role |
|-----|------|
| `MASTER_DATASET_FORMAT.md` | Training schema |
| `MASTER_DATASET_SUMMARY.md` | Dataset design principles |
| `QUICK_START.md` | Enrichment / usage |
| `EXAMPLE_RECORDS.md` | Router examples |
| `data/policies/README.md` | Synthetic corpus warning |
| `eval_results/README.md` | Intent + knowledge eval caveats |
| `eval_results_length_capped/README.md` | Length-capped eval caveats |
| `docs/ENTERPRISE_ASSISTANT_BRD_AND_SPEC.md` | **This document — primary handoff** |

### Appendix F — Developer quick-start (local Policy path)

```bash
# Install deps (Python 3.12)
pip install -r requirements.txt

# Build / refresh local corpus index
python -m app.knowledge.ingest --force

# Interactive ask (default or length-capped)
python scripts/ask_cli.py
python scripts/ask_cli.py --pipeline length_capped --debug

# HTTP API (default pipeline today)
uvicorn app.api.main:app --host 0.0.0.0 --port 8000
# POST /knowledge/ask  {"query":"What is maternity leave?"}

# Evals
python scripts/evaluate_intent_classifier.py
python scripts/evaluate_knowledge_pipeline.py
python scripts/evaluate_length_capped_pipeline.py
```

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

*End of document — Version 1.1 (developer handoff)*
