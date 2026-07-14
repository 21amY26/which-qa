# Master Dataset Format — Router-Centric Enterprise Assistant

## Overview

The master dataset is a **router-centric** schema designed to support the full NLU pipeline of an enterprise assistant:

- **Intent Classification** — predict intent from utterance
- **Domain Classification** — predict domain from utterance  
- **Named Entity Recognition (NER)** — extract and validate `entity_json`
- **Routing Decisions** — select API / Policy / Hybrid path based on intent
- **Parameter Validation** — verify all `required_slots` are populated and correctly sourced
- **End-to-End Pipeline Testing** — validate that extracted entities map correctly to API parameters
- **Dialogue/Multi-turn Expansion** — extensible for follow-up intents, disambiguation, etc.

## Schema Definition

```json
{
  "sample_id": "HR_00001",
  "domain": "HR",
  "intent": "leave_balance",
  "utterance": "How many casual leaves do I have left for April?",
  "entity_json": {
    "leave_type": "Casual",
    "month": "April"
  },
  "api_name": "get_leave_balance",
  "required_slots": ["leave_type"],
  "source": "API",
  "response_type": "template",
  "slot_source": {
    "employee_id": "auth_context",
    "leave_type": "user"
  },
  "language": "en",
  "split": "train"
}
```

### Field Definitions

| Field           | Type          | Purpose                                                                                                         | Example                       |
|-----------------|---------------|-----------------------------------------------------------------------------------------------------------------|-------------------------------|
| `sample_id`     | string        | Unique identifier (domain-prefixed + sequence)                                                                  | `HR_00001`                    |
| `domain`        | string (enum) | Business domain: HR / Finance / IT / PMO / Administration / General                                             | `HR`                          |
| `intent`        | string (enum) | User intent (48 total across domains)                                                                           | `leave_balance`               |
| `utterance`     | string        | User's natural language query (may contain typos, slang, Hinglish, etc.)                                         | `"How many casual leaves..."` |
| `entity_json`   | JSON object   | Canonical entities for this intent, using **snake_case keys only**. Keys drawn from ENTITY_TAXONOMY.           | `{"leave_type": "Casual"}`    |
| `api_name`      | string/null   | Name of the backend API/workflow. `null` for Policy-only intents.                                               | `"get_leave_balance"`         |
| `required_slots`| JSON array    | List of entity keys that **must** be extracted/populated before routing/API call                                | `["leave_type"]`              |
| `source`        | enum          | Routing destination: `API` (structured backend), `Policy` (RAG+QA), `Hybrid` (requires SLM reasoning)          | `"API"`                       |
| `response_type` | enum          | How to generate the response: `template` (fill placeholders), `extractive_qa` (retrieve from policy), `slm` | `"template"`                  |
| `slot_source`   | JSON object   | **Where each parameter comes from** — key: slot name, value: one of: `user`, `auth_context`, `external`, `system` | `{"employee_id": "auth_context"}` |
| `language`      | enum          | Language variant: `en` (English), `hi` (Hindi), `hinglish` (Hindi+English)                                      | `"en"`                        |
| `split`         | enum          | Data split: `train`, `val` (validation), `test`                                                                 | `"train"`                     |

## Canonical Entity Taxonomy

All entity values are drawn from a **centralized taxonomy** with snake_case keys. This ensures:

1. **Consistency** — all instances of "leave_type" use the same key name
2. **Discoverability** — NER models see consistent patterns across domains
3. **Slot Mapping** — easy to validate that extracted slots map to required API parameters
4. **Extensibility** — new intents can reference existing entity types without defining new ones

### Entity Categories (by API parameter domain)

#### Employee
- `employee_name`, `employee_email`, `employee_id`, `manager_name`, `designation`, `department`, `location`, `business_unit`, `team`

#### Leave
- `leave_type`, `leave_status`, `leave_reason`, `leave_duration`, `holiday_name`

#### Time
- `date`, `day`, `week`, `month`, `quarter`, `year`, `financial_year`, `time_period`

#### Finance
- `claim_id`, `claim_type`, `policy_name`, `insurance_type`, `expense_type`, `expense_id`, `currency`, `amount`

#### Payroll
- `salary_component`, `pay_period`, `payslip_month`, `tax_document`

#### Project / PMO
- `project_name`, `project_code`, `client_name`, `allocation_type`, `timesheet_status`, `timesheet_period`

#### IT
- `software_name`, `application_name`, `device_type`, `device_name`, `asset_id`, `ticket_id`, `access_role`, `operating_system`

#### Admin
- `meeting_room`, `office_location`, `facility_name`, `visitor_name`, `travel_type`

#### Documents
- `document_name`, `form_name`, `handbook_section`, `policy_name`

#### Generic
- `status`, `priority`, `reference_number`, `approval_stage`

## Slot Source Types

The `slot_source` field reveals **where each parameter comes from at runtime**:

| Source         | Meaning                                                               | Example Use Case                                     |
|----------------|-----------------------------------------------------------------------|------------------------------------------------------|
| `auth_context` | From JWT / SSO token (employee_id, department, manager_id, etc.)     | `employee_id` always comes from auth                 |
| `user`         | Extracted from user's utterance by NER                                | `leave_type` extracted from "casual leave"           |
| `external`     | From external service (MS Graph, HR API, etc.) not mentioned by user  | `manager_name` looked up via `employee_id`           |
| `system`       | Injected by system based on context (no user input, no auth needed)   | `policy_name` = "Maternity Leave" for that intent    |

**This field is critical for:**

1. **NER Training** — know which entities to extract (label only `user`-sourced slots in training)
2. **Slot Validation** — skip required slots that aren't user-extractable
3. **Error Handling** — if `manager_name` fails to load, it's an external service error, not a parsing error
4. **Clarification Dialogs** — only ask users for clarification on `user`-sourced slots

## Intent Metadata

Each of the 48 intents is mapped to:

- **api_name** — backend service to call (or `null` if no API)
- **required_slots** — which entities must be present
- **source** — routing path (API / Policy / Hybrid)
- **response_type** — how to generate the answer
- **slot_source** — where each slot comes from

Example:

```python
"leave_balance": {
    "api_name": "get_leave_balance",
    "required_slots": ["leave_type"],
    "source": "API",
    "response_type": "template",
    "slot_sources": {
        "employee_id": "auth_context",
        "leave_type": "user",
    },
},
```

## Response Types

### 1. `template`
**When:** Intent routes to API, response is deterministic.  
**Example:**  
```
Template: "You have {remaining} of {total} annual leave days remaining."
Response: "You have 7 of 18 annual leave days remaining."
```

### 2. `extractive_qa`
**When:** Intent queries policy documents; answer is verbatim excerpt from policy.  
**Example:**  
```
Question: "How many annual leave days do employees get?"
Retrieved chunk: "Employees are entitled to 18 annual leave days per financial year..."
Response: "Employees are entitled to 18 annual leave days per financial year..."
```

### 3. `slm` (Small Language Model)
**When:** Intent requires reasoning, summarization, or explanation (not deterministic).  
**Example:**  
```
Query: "Compare my leave options"
Response: "Your annual leave has no carryover, but casual and sick leave roll over..."
```

## Data Splits

- **train** (~11,500 records) — used for training intent classifier, NER, entity extractor
- **val** (future) — tuning thresholds, measuring per-intent performance
- **test** (future) — final held-out evaluation before deployment

## Usage Examples

### Example 1: API-based intent

```json
{
  "sample_id": "HR_00015",
  "domain": "HR",
  "intent": "leave_balance",
  "utterance": "pls check my casual leave balance asap",
  "entity_json": {
    "leave_type": "Casual"
  },
  "api_name": "get_leave_balance",
  "required_slots": ["leave_type"],
  "source": "API",
  "response_type": "template",
  "slot_source": {
    "employee_id": "auth_context",
    "leave_type": "user"
  },
  "language": "en",
  "split": "train"
}
```

**Router behavior:**
1. Classify intent → `leave_balance`
2. Extract entities → `{"leave_type": "Casual"}`
3. Validate slots → `leave_type` present ✓
4. Check routing → source=API, api_name=`get_leave_balance`
5. Hydrate parameters:
   - `employee_id` ← from JWT
   - `leave_type` ← from NER
6. Call `GET /hr/v1/leaves/balance?employee_id=EMP123&leave_type=Casual`
7. Fill template with response

### Example 2: Policy-based intent

```json
{
  "sample_id": "HR_00234",
  "domain": "HR",
  "intent": "leave_policy",
  "utterance": "What is the maternity leave policy?",
  "entity_json": {
    "policy_name": "Maternity Leave"
  },
  "api_name": null,
  "required_slots": ["policy_name"],
  "source": "Policy",
  "response_type": "extractive_qa",
  "slot_source": {
    "policy_name": "system"
  },
  "language": "en",
  "split": "train"
}
```

**Router behavior:**
1. Classify intent → `leave_policy`
2. Route path → source=Policy, api_name=null
3. Policy name is "system" sourced (not extracted from user) → hardcoded to "Maternity Leave"
4. Embed query + retrieve from policy docs
5. Run extractive QA on top chunk
6. Return excerpt with citation

### Example 3: Hybrid intent (requires reasoning)

```json
{
  "sample_id": "FIN_0312",
  "domain": "Finance",
  "intent": "insurance_policy",
  "utterance": "Can I claim physiotherapy under my insurance?",
  "entity_json": {
    "treatment": "Physiotherapy"
  },
  "api_name": "get_employee_insurance",
  "required_slots": ["treatment"],
  "source": "Hybrid",
  "response_type": "slm",
  "slot_source": {
    "treatment": "user"
  },
  "language": "en",
  "split": "train"
}
```

**Router behavior:**
1. Classify intent → `insurance_policy`
2. Route path → source=Hybrid (combines API + reasoning)
3. Extract entity → `{"treatment": "Physiotherapy"}`
4. Query API → `get_employee_insurance(employee_id, treatment)`
5. Get back coverage details (JSON)
6. Pass to Small LM: "User is asking if {treatment} is covered. Policy says {coverage_details}. Answer in natural English."
7. Return SLM-generated explanation

## Generating Master Datasets

### From scratch

Use `scripts/enrich_master_dataset.py`:

```bash
python scripts/enrich_master_dataset.py
```

This script:
1. Reads `intents_train.jsonl` and `intents_eval.jsonl` (generated by `generate_intent_data.py`)
2. Maps each intent to routing metadata (api_name, required_slots, source, etc.)
3. Generates realistic entities from ENTITY_TAXONOMY
4. Outputs `master_dataset_train.jsonl` and `master_dataset_eval.jsonl`

### Manual additions

Edit the intent metadata dictionary in `enrich_master_dataset.py` to add:
- New intents
- New entity types (add to ENTITY_TAXONOMY)
- New API endpoints
- New response types (e.g., if an intent requires complex summarization)

## Downstream Use Cases

### 1. Intent Classification Training

```python
for record in master_dataset:
    if record["split"] == "train":
        X.append(record["utterance"])
        y.append(record["intent"])
```

### 2. NER / Entity Extraction Training

```python
for record in master_dataset:
    if record["split"] == "train" and record["slot_source"].get("leave_type") == "user":
        # Extract utterance, label entities for BIO tagging
        utterance = record["utterance"]
        entities = record["entity_json"]
        # → BIO labels
```

### 3. Router Validation

```python
for record in master_dataset:
    predicted_intent = classifier(record["utterance"])
    predicted_entities = ner(record["utterance"])
    
    # Check: do predicted entities satisfy required_slots?
    required = set(record["required_slots"])
    extracted = set(predicted_entities.keys())
    
    if not required.issubset(extracted):
        print(f"MISSING SLOTS: {required - extracted}")
        # → trigger clarification or fallback
```

### 4. End-to-End Pipeline Testing

```python
for record in master_dataset:
    utterance = record["utterance"]
    expected_intent = record["intent"]
    expected_api = record["api_name"]
    expected_slots = record["required_slots"]
    
    # Run full pipeline
    intent = classifier(utterance)
    entities = ner(utterance)
    api_to_call = router(intent)
    
    # Validate
    assert intent == expected_intent, f"Intent mismatch: {intent} vs {expected_intent}"
    assert set(entities.keys()) >= set(expected_slots), f"Missing slots"
    assert api_to_call == expected_api, f"API mismatch"
    
    print("✓ Pipeline check passed")
```

## Statistics

- **Total records:** 14,400 (11,520 train + 2,880 eval)
- **Domains:** 6 (HR, Finance, IT, PMO, Administration, General)
- **Intents:** 48 (300 per intent)
- **Unique entity types:** ~80 (canonical, snake_case)
- **Source distribution:**
  - API: ~60%
  - Policy: ~25%
  - Hybrid: ~15%
- **Response types:**
  - template: ~50%
  - extractive_qa: ~25%
  - slm: ~25%

## Future Extensions

1. **Multi-turn dialogues** — add `parent_sample_id`, `dialogue_turn`, `context_json`
2. **Clarification examples** — add `clarification_needed`, `ambiguous_slots`
3. **Error cases** — add records for out-of-domain queries, malformed inputs
4. **Language variants** — generate Hinglish and Hindi versions (`language="hinglish"`)
5. **Adversarial examples** — add records designed to break the pipeline
6. **Paraphrases** — multiple utterances for the same (intent, entity_json) pair
