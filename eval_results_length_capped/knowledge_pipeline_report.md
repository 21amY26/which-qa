# Length-Capped Knowledge Pipeline — Evaluation Report

Same end-to-end knowledge path as the default pipeline, with hard **max input / max output** budgets:

- Reject queries longer than `MAX_QUERY_CHARS` (default 500)
- Per-chunk extractive QA within `MAX_SEQ_LEN` (default 384) and `MAX_ANSWER_LEN` tokens (default 64)
- Final answer hard-capped to `MAX_ANSWER_CHARS_CAPPED` (default 300)

**Backend:** `local` synthetic corpus — see `eval_results_length_capped/README.md` for the real-data caveat.

## Aggregate summary

| Metric | Value |
|---|---|
| Total queries | 22 |
| Routing pass rate | 95.5% (21/22) |
| Correctly gated off (non-Policy) | 3/3 |
| Correctly fail-closed (no corpus) | 2/2 |
| Correctly routed to policy+scope | 16/17 |
| Avg total latency (ms) | 553.2 |
| Avg classify latency (ms) | 19.5 |
| Avg retrieve latency (ms) | 19.1 |
| Avg rerank latency (ms) | 263.7 |
| Avg QA latency (ms) | 250.8 |
| Avg vector score (top-1, policy queries) | 0.6393 |
| Avg rerank score (top-1, policy queries) | 5.6069 |
| Avg QA answer score (policy queries) | 0.4879 |

## Per-query results

### `hr-01` [PASS] — HR leave

**Query:** How many weeks of maternity leave am I entitled to?
**Query chars:** 51
**Note:** Should route to hr_handbook and extract '26 weeks'.

- Detected: domain=`HR` (0.9192), intent=`leave_policy` (0.6944), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['hr_handbook']` → Actual route=`policy` / scopes=`['hr_handbook']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- **Answer** (10 chars, score=0.4857): twenty-six
- Citations: Employee Handbook [employee_handbook-001]
- Latency (ms): classify=92.77, retrieve=57.76, rerank=368.02, qa=430.8, total=949.58

### `hr-02` [PASS] — HR leave

**Query:** What is the minimum notice period required if I resign?
**Query chars:** 55
**Note:** Should route to hr_handbook (offboarding section).

- Detected: domain=`HR` (0.8829), intent=`offboarding` (0.7688), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['hr_handbook']` → Actual route=`policy` / scopes=`['hr_handbook']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- **Answer** (25 chars, score=0.9346): thirty (30) calendar days
- Citations: Employee Handbook [employee_handbook-005]
- Latency (ms): classify=17.25, retrieve=24.57, rerank=342.15, qa=397.37, total=781.66

### `hr-03` [PASS] — HR leave

**Query:** How many days of privilege leave do I accrue every year?
**Query chars:** 56

- Detected: domain=`HR` (0.8868), intent=`leave_policy` (0.4324), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['hr_handbook']` → Actual route=`policy` / scopes=`['hr_handbook']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- **Answer** (8 chars, score=0.555): eighteen
- Citations: Employee Handbook [employee_handbook-002]
- Latency (ms): classify=17.82, retrieve=25.66, rerank=351.42, qa=418.25, total=813.34

### `hr-04` [PASS] — HR handbook

**Query:** What happens on day one of new employee onboarding?
**Query chars:** 51

- Detected: domain=`HR` (0.8326), intent=`onboarding` (0.9275), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['hr_handbook']` → Actual route=`policy` / scopes=`['hr_handbook']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- **Answer** (179 chars, score=0.2876): complete identity verification, receive a laptop and access credentials, and attend a mandatory orientation session covering the code of conduct and information security awareness
- Citations: Employee Handbook [employee_handbook-004]
- Latency (ms): classify=16.91, retrieve=23.41, rerank=359.16, qa=382.74, total=782.47

### `hr-05` [PASS] — HR handbook

**Query:** How long is the probation period for new hires before confirmation?
**Query chars:** 67

- Detected: domain=`HR` (0.8102), intent=`onboarding` (0.8701), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['hr_handbook']` → Actual route=`policy` / scopes=`['hr_handbook']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- **Answer** (10 chars, score=0.9098): six months
- Citations: Employee Handbook [employee_handbook-004]
- Latency (ms): classify=18.76, retrieve=23.6, rerank=353.84, qa=399.48, total=795.86

### `hr-06` [PASS] — HR travel

**Query:** What is the per diem allowance for domestic business travel?
**Query chars:** 60
**Note:** travel_policy intent -> hr_handbook per corpus_scopes.yaml.

- Detected: domain=`Administration` (0.7641), intent=`travel_policy` (0.7778), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['hr_handbook']` → Actual route=`policy` / scopes=`['hr_handbook']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- **Answer** (17 chars, score=0.7176): INR 1,500 per day
- Citations: Employee Handbook [employee_handbook-007]
- Latency (ms): classify=16.67, retrieve=24.23, rerank=356.89, qa=388.21, total=786.18

### `it-01` [PASS] — IT/ISMS security

**Query:** What is the minimum password length required by the security policy?
**Query chars:** 68

- Detected: domain=`IT` (0.9023), intent=`security_policy` (0.8108), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['it_isms']` → Actual route=`policy` / scopes=`['it_isms']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- **Answer** (31 chars, score=0.2685): at least twelve (12) characters
- Citations: Corporate Information Security Policy [corporate_information_security_policy-001]; Isms Awareness And Communication Plan [isms_awareness_and_communication_plan-000]; Information Security Risk Management Standard [information_security_risk_management_standard-001]
- Latency (ms): classify=15.15, retrieve=21.33, rerank=564.4, qa=302.16, total=903.23

### `it-02` [PASS] — IT/ISMS security

**Query:** How often must employees complete information security awareness training?
**Query chars:** 74

- Detected: domain=`IT` (0.8224), intent=`security_policy` (0.7751), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['it_isms']` → Actual route=`policy` / scopes=`['it_isms']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- **Answer** (24 chars, score=0.497): within fifteen (15) days
- Citations: Isms Awareness And Communication Plan [isms_awareness_and_communication_plan-000]; Corporate Information Security Policy [corporate_information_security_policy-001]; Information Security Risk Management Standard [information_security_risk_management_standard-001]
- Latency (ms): classify=15.51, retrieve=25.19, rerank=536.35, qa=297.73, total=874.96

### `it-03` [PASS] — IT/ISMS security

**Query:** How is company data classified under the information security standard?
**Query chars:** 71

- Detected: domain=`IT` (0.7891), intent=`security_policy` (0.8503), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['it_isms']` → Actual route=`policy` / scopes=`['it_isms']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- **Answer** (10 chars, score=0.187): Restricted
- Citations: Information Security Classification Standard [information_security_classification_standard-000]; Isms Policy Manual [isms_policy_manual-000]; Isms Awareness And Communication Plan [isms_awareness_and_communication_plan-000]; Corporate Information Security Policy [corporate_information_security_policy-000]
- Latency (ms): classify=14.2, retrieve=23.04, rerank=538.92, qa=273.56, total=849.94

### `it-04` [FAIL] — IT/ISMS security

**Query:** What should I do immediately if I lose my company laptop?
**Query chars:** 57

- Detected: domain=`IT` (0.9031), intent=`asset_request` (0.8124), policy_gate_source=`API`
- Expected route=`policy` / scopes=`['it_isms']` → Actual route=`reject` / scopes=`[]` (route_pass=False, scope_pass=False)
- Reason: Intent 'asset_request' is not a Policy/extractive_qa route (source=API). Not handled by knowledge path.
- Latency (ms): classify=17.82, retrieve=0.0, rerank=0.0, qa=0.0, total=17.85

### `fin-01` [PASS] — Finance insurance (accident)

**Query:** What is the sum insured under the Group Personal Accident policy?
**Query chars:** 65
**Entities:** `{'insurance_type': 'accident'}`
**Note:** insurance_type slot should narrow finance_health_all -> finance_accident.

- Detected: domain=`Finance` (0.8423), intent=`insurance_policy` (0.686), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['finance_accident']` → Actual route=`policy` / scopes=`['finance_accident']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- **Answer** (26 chars, score=0.6858): INR 10,00,000 per employee
- Citations: Gpa Renewal Policy [gpa_renewal_policy-000]
- Latency (ms): classify=16.17, retrieve=22.99, rerank=118.87, qa=291.85, total=450.06

### `fin-02` [PASS] — Finance insurance (mediclaim)

**Query:** How do I get pre-authorization for a cashless hospitalization claim?
**Query chars:** 68
**Entities:** `{'insurance_type': 'mediclaim'}`

- Detected: domain=`Finance` (0.9384), intent=`claim_process` (0.727), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['finance_mediclaim']` → Actual route=`policy` / scopes=`['finance_mediclaim']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- **Answer** (95 chars, score=0.2827): searchable within the Volo portal by city, pin code, or hospital name, and is refreshed monthly
- Citations: Volo Portal Claim Manual [volo_portal_claim_manual-000]; Group Mediclaim Policy [group_mediclaim_policy-002]
- Latency (ms): classify=17.56, retrieve=25.88, rerank=199.37, qa=280.82, total=523.83

### `fin-03` [PASS] — Finance insurance (GTL)

**Query:** What is the life insurance cover amount under the Group Term Life policy?
**Query chars:** 73
**Entities:** `{'insurance_type': 'GTL'}`

- Detected: domain=`Finance` (0.9425), intent=`insurance_policy` (0.8751), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['finance_gtl']` → Actual route=`policy` / scopes=`['finance_gtl']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- **Answer** (22 chars, score=0.6859): 50,00,000 per employee
- Citations: Gtl Policy [gtl_policy-000]
- Latency (ms): classify=16.4, retrieve=23.91, rerank=104.12, qa=284.26, total=428.95

### `fin-04` [PASS] — Finance insurance (general)

**Query:** What health insurance coverage is provided to employees and their families?
**Query chars:** 75
**Note:** No insurance_type slot -> stays at broad finance_health_all scope.

- Detected: domain=`Finance` (0.8885), intent=`insurance_policy` (0.9193), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['finance_health_all']` → Actual route=`policy` / scopes=`['finance_health_all']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- **Answer** (15 chars, score=0.4754): Group Term Life
- Citations: Group Mediclaim Policy [group_mediclaim_policy-000]; Gtl Policy [gtl_policy-000]; Gpa Renewal Policy [gpa_renewal_policy-000]
- Latency (ms): classify=18.12, retrieve=26.01, rerank=445.0, qa=290.79, total=780.09

### `fin-05` [PASS] — Finance claim process

**Query:** How many days do I have to submit a reimbursement claim after hospital discharge?
**Query chars:** 81
**Note:** claim_process intent -> finance_health_all.

- Detected: domain=`Finance` (0.9501), intent=`claim_process` (0.5828), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['finance_health_all']` → Actual route=`policy` / scopes=`['finance_health_all']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- **Answer** (5 chars, score=0.5271): seven
- Citations: Volo Portal Claim Manual [volo_portal_claim_manual-001]; Gpa Renewal Policy [gpa_renewal_policy-003]; Gtl Policy [gtl_policy-003]
- Latency (ms): classify=16.78, retrieve=26.52, rerank=462.51, qa=302.64, total=808.65

### `adv-01` [PASS] — Adversarial: API-style (should be gated off)

**Query:** What is my current leave balance for this year?
**Query chars:** 47
**Note:** leave_balance is source=API -> not handled by the knowledge/Policy route.

- Detected: domain=`HR` (0.8708), intent=`leave_balance` (0.8623), policy_gate_source=`API`
- Expected route=`reject` / scopes=`None` → Actual route=`reject` / scopes=`[]` (route_pass=True, scope_pass=True)
- Reason: Intent 'leave_balance' is not a Policy/extractive_qa route (source=API). Not handled by knowledge path.
- Latency (ms): classify=17.13, retrieve=0.0, rerank=0.0, qa=0.0, total=17.16

### `adv-02` [PASS] — Adversarial: fail-closed (no corpus)

**Query:** What is the process for claiming reimbursement of travel expenses?
**Query chars:** 66
**Note:** reimbursement_policy is Policy but intent_scopes maps to [] -> fail-closed.

- Detected: domain=`Finance` (0.7628), intent=`reimbursement_policy` (0.6926), policy_gate_source=`Policy`
- Expected route=`fail_closed` / scopes=`None` → Actual route=`fail_closed` / scopes=`[]` (route_pass=True, scope_pass=True)
- Reason: Policy intent 'reimbursement_policy' has no indexed corpus scopes (fail-closed).
- **Answer** (85 chars, score=None): This policy topic is not available in the indexed knowledge corpus yet (fail-closed).
- Latency (ms): classify=17.27, retrieve=0.0, rerank=0.0, qa=0.0, total=17.3

### `adv-03` [PASS] — Adversarial: fail-closed (no corpus)

**Query:** What is the project policy for changing a project's assigned manager?
**Query chars:** 69
**Note:** project_policy is Policy but PMO has no indexed corpus -> fail-closed.

- Detected: domain=`PMO` (0.9219), intent=`project_policy` (0.6546), policy_gate_source=`Policy`
- Expected route=`fail_closed` / scopes=`None` → Actual route=`fail_closed` / scopes=`[]` (route_pass=True, scope_pass=True)
- Reason: Policy intent 'project_policy' has no indexed corpus scopes (fail-closed).
- **Answer** (85 chars, score=None): This policy topic is not available in the indexed knowledge corpus yet (fail-closed).
- Latency (ms): classify=18.41, retrieve=0.0, rerank=0.0, qa=0.0, total=18.44

### `adv-04` [PASS] — Adversarial: non-policy chit-chat (should be gated off)

**Query:** Thanks a lot, that's all I needed for now!
**Query chars:** 42
**Note:** thanks is source=Hybrid -> not handled by the knowledge/Policy route.

- Detected: domain=`General` (0.9092), intent=`thanks` (0.9309), policy_gate_source=`Hybrid`
- Expected route=`reject` / scopes=`None` → Actual route=`reject` / scopes=`[]` (route_pass=True, scope_pass=True)
- Reason: Intent 'thanks' is not a Policy/extractive_qa route (source=Hybrid). Not handled by knowledge path.
- Latency (ms): classify=17.9, retrieve=0.0, rerank=0.0, qa=0.0, total=17.92

### `adv-05` [PASS] — Adversarial: in-scope route, no good matching content

**Query:** What is the company's dress code policy for the office?
**Query chars:** 55
**Note:** handbook_query -> hr_handbook resolves and retrieval runs, but the synthetic corpus has no dress-code content, so this exercises the low-QA-confidence 'could not extract a confident answer' path rather than a real answer.

- Detected: domain=`HR` (0.873), intent=`handbook_query` (0.8785), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['hr_handbook']` → Actual route=`policy` / scopes=`['hr_handbook']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- **Answer** (131 chars, score=0.0): I found related policy documents, but could not extract a confident answer. Please rephrase or ask about a specific policy section.
- Citations: Employee Handbook [employee_handbook-000]
- Latency (ms): classify=15.23, retrieve=22.02, rerank=357.1, qa=382.2, total=776.69

### `len-01` [PASS] — Length limit: oversize query (should reject)

**Query:** Please explain maternity leave entitlements and related HR clauses maternity leave entitlements and related HR clauses maternity leave entitlements and related HR clauses maternity leave entitlements and related HR clauses maternity leave entitlements and related HR clauses maternity leave entitleme…
**Query chars:** 2095
**Note:** Intentionally longer than MAX_QUERY_CHARS; length-capped pipeline must reject.

- Detected: domain=`None` (None), intent=`None` (None), policy_gate_source=`None`
- Expected route=`reject` / scopes=`None` → Actual route=`reject` / scopes=`[]` (route_pass=True, scope_pass=True)
- Reason: Query exceeds max input length (2094 > 500 characters). Please shorten your question and try again.
- Latency (ms): classify=0.0, retrieve=0.0, rerank=0.0, qa=0.0, total=0.0

### `len-02` [PASS] — Length limit: short query still answers

**Query:** How many weeks of maternity leave?
**Query chars:** 34
**Note:** Control case — same topic as hr-01, must still succeed under caps.

- Detected: domain=`HR` (0.9178), intent=`leave_policy` (0.4683), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['hr_handbook']` → Actual route=`policy` / scopes=`['hr_handbook']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- **Answer** (10 chars, score=0.3059): twenty-six
- Citations: Employee Handbook [employee_handbook-001]
- Latency (ms): classify=15.57, retrieve=23.06, rerank=343.64, qa=393.9, total=776.35
