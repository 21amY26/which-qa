# Example Master Dataset Records

These are realistic examples of what the enriched master dataset contains.

## API-based: Leave Balance Query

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

**Router flow:**
1. Classify: `leave_balance` ✓
2. Extract: `leave_type="Casual"` (from NER) ✓
3. Validate: `required_slots=["leave_type"]` → has it ✓
4. Route: `source="API"` → call `get_leave_balance`
5. Hydrate params:
   - `employee_id` ← JWT (auth_context)
   - `leave_type` ← NER (user)
6. Call API: `GET /hr/v1/leaves/balance?employee_id=EMP123&leave_type=Casual`
7. Response: `{"remaining": 7, "total": 18, ...}`
8. Fill template: `"You have 7 of 18 casual leave days remaining."`

---

## Policy-based: Leave Policy Query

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

**Router flow:**
1. Classify: `leave_policy` ✓
2. Extract: NER returns nothing (no user slots needed)
3. Validate: No user slots required ✓
4. Route: `source="Policy"` → RAG + QA
5. Policy name: `"Maternity Leave"` (system-sourced, hardcoded)
6. Retrieve: Embed query, search policy docs
7. Found: "Employees on maternity leave are entitled to..."
8. Extract span via QA model
9. Response: "Employees on maternity leave are entitled to..." + citation

---

## Hybrid: VPN Troubleshooting (Requires Reasoning)

```json
{
  "sample_id": "IT_0342",
  "domain": "IT",
  "intent": "vpn_help",
  "utterance": "VPN is not working, urgent!!",
  "entity_json": {
    "operating_system": "Windows"
  },
  "api_name": "get_vpn_troubleshooting",
  "required_slots": ["operating_system"],
  "source": "Hybrid",
  "response_type": "slm",
  "slot_source": {
    "operating_system": "user"
  },
  "language": "en",
  "split": "train"
}
```

**Router flow:**
1. Classify: `vpn_help` ✓
2. Extract: `operating_system="Windows"` (from NER) ✓
3. Validate: `required_slots=["operating_system"]` → has it ✓
4. Route: `source="Hybrid"` → API + SLM reasoning
5. Call API: `get_vpn_troubleshooting(employee_id=EMP123, operating_system="Windows")`
6. Get back: `{"error_codes": [...], "troubleshooting_steps": [...]}`
7. Prompt SLM: "User says VPN isn't working on Windows. Help troubleshoot: {steps}"
8. Response: SLM-generated explanation (conversational, not templated)

---

## API with Multiple Slots: Timesheet Submission

```json
{
  "sample_id": "PMO_0156",
  "domain": "PMO",
  "intent": "timesheet_submission",
  "utterance": "submit my timesheet for week 28 please",
  "entity_json": {
    "timesheet_period": "Week 28"
  },
  "api_name": "submit_timesheet",
  "required_slots": ["timesheet_period"],
  "source": "API",
  "response_type": "template",
  "slot_source": {
    "employee_id": "auth_context",
    "timesheet_period": "user",
    "project_code": "external"
  },
  "language": "en",
  "split": "train"
}
```

**Router flow:**
1. Classify: `timesheet_submission` ✓
2. Extract: `timesheet_period="Week 28"` (from NER)
3. Validate: `required_slots=["timesheet_period"]` → has it ✓
4. Slot resolution:
   - `employee_id`: from auth_context (JWT) ← no extraction needed
   - `timesheet_period`: from user (NER) ← extracted
   - `project_code`: from external (HR system lookup) ← call HR API to find employee's project
5. Call API with all resolved params
6. Response: `{"status": "submitted", ...}`
7. Fill template: `"Your timesheet for week 28 has been submitted."`

---

## Finance: Claim Status (With Complex Entity Extraction)

```json
{
  "sample_id": "FIN_0102",
  "domain": "Finance",
  "intent": "claim_status",
  "utterance": "Check status of claim CLM20391",
  "entity_json": {
    "claim_id": "CLM20391"
  },
  "api_name": "get_claim_status",
  "required_slots": ["claim_id"],
  "source": "API",
  "response_type": "template",
  "slot_source": {
    "employee_id": "auth_context",
    "claim_id": "user"
  },
  "language": "en",
  "split": "train"
}
```

**Router flow:**
1. Classify: `claim_status` ✓
2. Extract: `claim_id="CLM20391"` (NER pulls the reference number)
3. Validate: `required_slots=["claim_id"]` → has it ✓
4. Call API: `get_claim_status(employee_id=EMP123, claim_id=CLM20391)`
5. Response: `{"status": "approved", "amount": 15000, ...}`
6. Fill template: `"Your claim CLM20391 has been approved for 15,000 INR."`

---

## General: Greeting (No Entities, No API)

```json
{
  "sample_id": "GEN_0042",
  "domain": "General",
  "intent": "greeting",
  "utterance": "hii how r u",
  "entity_json": {},
  "api_name": null,
  "required_slots": [],
  "source": "Hybrid",
  "response_type": "slm",
  "slot_source": {},
  "language": "en",
  "split": "train"
}
```

**Router flow:**
1. Classify: `greeting` ✓
2. Extract: No entities needed
3. Validate: No required slots ✓
4. Route: `source="Hybrid"` → SLM (conversational response)
5. Call SLM: "User greeted with 'hii how r u'. Generate friendly response."
6. Response: SLM generates something like "Hi! I'm here to help with your HR, Finance, IT, and admin questions. What can I assist you with?"

---

## Multi-Slot with External Data: Organization Structure

```json
{
  "sample_id": "HR_0203",
  "domain": "HR",
  "intent": "organization_structure",
  "utterance": "Who reports to John?",
  "entity_json": {
    "employee_name": "John"
  },
  "api_name": "get_organization_structure",
  "required_slots": ["employee_name"],
  "source": "API",
  "response_type": "template",
  "slot_source": {
    "employee_name": "user"
  },
  "language": "en",
  "split": "train"
}
```

**Router flow:**
1. Classify: `organization_structure` ✓
2. Extract: `employee_name="John"` (from NER)
3. Validate: `required_slots=["employee_name"]` → has it ✓
4. Resolve: Convert name → employee_id via HR system
   - Lookup: "John" → `employee_id=EMP456`
5. Call API: `get_organization_structure(employee_id=EMP456)`
6. Response: `{"direct_reports": ["Alice", "Bob", "Carol"]}`
7. Fill template: `"John has 3 direct reports: Alice, Bob, and Carol."`

---

## Noisy Input: Leave Application with Typos & Slang

```json
{
  "sample_id": "HR_0567",
  "domain": "HR",
  "intent": "leave_application",
  "utterance": "pls aprove my casul leav 4 tmrw asap",
  "entity_json": {
    "leave_type": "Casual",
    "date": "2026-07-09"
  },
  "api_name": "submit_leave_request",
  "required_slots": ["leave_type", "date"],
  "source": "API",
  "response_type": "template",
  "slot_source": {
    "employee_id": "auth_context",
    "leave_type": "user",
    "date": "user"
  },
  "language": "en",
  "split": "train"
}
```

**Router flow:**
1. Classify: `leave_application` ✓
   (Model learned this from noisy training)
2. Extract: 
   - NER finds `leave_type="Casual"` (handles typo "casul")
   - Date parser finds `date="2026-07-09"` (from "tmrw")
3. Validate: Both required slots found ✓
4. Call API: `submit_leave_request(employee_id=EMP123, leave_type=Casual, date=2026-07-09)`
5. Response: `{"request_id": "REQ789", "status": "submitted"}`
6. Fill template: `"Your leave request for Casual leave on July 9, 2026 has been submitted (REQ789). Your manager will review it."`

---

## Hinglish: Code-Switched Query

```json
{
  "sample_id": "HR_0678",
  "domain": "HR",
  "intent": "leave_balance",
  "utterance": "boss ne kaha meri leave balance check karo",
  "entity_json": {
    "leave_type": "Annual"
  },
  "api_name": "get_leave_balance",
  "required_slots": ["leave_type"],
  "source": "API",
  "response_type": "template",
  "slot_source": {
    "employee_id": "auth_context",
    "leave_type": "user"
  },
  "language": "hinglish",
  "split": "train"
}
```

**Router flow:** Same as English leave_balance, but with language="hinglish" for training language-aware models.

---

## Summary: Column Usage Across Examples

| Column | Classified | Entity Extracted | Routed | API Called | Response Built |
|--------|---|---|---|---|---|
| `utterance` | ✓ | ✓ | - | - | - |
| `intent` | ✓ | - | ✓ | ✓ | - |
| `entity_json` | - | ✓ | - | ✓ | - |
| `api_name` | - | - | ✓ | ✓ | - |
| `required_slots` | - | - | ✓ | ✓ | - |
| `slot_source` | - | ✓ | ✓ | ✓ | - |
| `source` | - | - | ✓ | ✓ | ✓ |
| `response_type` | - | - | - | - | ✓ |

This design ensures every field serves multiple purposes and the dataset drives the full pipeline from NLU through routing to response generation.
