# Knowledge Pipeline — End-to-End Evaluation Report

**Backend:** `local` (self-contained `data/policies/` synthetic corpus — see `eval_results/README.md` for the real-data caveat). Every query below ran through the full `classify -> policy gate -> corpus scope -> retrieve -> rerank -> extractive QA -> format` pipeline.

## Aggregate summary

| Metric | Value |
|---|---|
| Total queries | 20 |
| Routing pass rate | 95.0% (19/20) |
| Correctly gated off (non-Policy) | 2/2 |
| Correctly fail-closed (no corpus) | 2/2 |
| Correctly routed to policy+scope | 15/16 |
| Avg total latency (ms) | 529.9 |
| Avg classify latency (ms) | 18.7 |
| Avg retrieve latency (ms) | 18.3 |
| Avg rerank latency (ms) | 267.9 |
| Avg QA latency (ms) | 224.8 |
| Avg vector score (top-1, policy queries) | 0.6346 |
| Avg rerank score (top-1, policy queries) | 5.5308 |
| Avg QA answer score (policy queries) | 0.3990 |

## Per-query results

### `hr-01` [PASS] — HR leave

**Query:** How many weeks of maternity leave am I entitled to?
**Note:** Should route to hr_handbook and extract '26 weeks'.

- Detected: domain=`HR` (0.9192), intent=`leave_policy` (0.6944), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['hr_handbook']` → Actual route=`policy` / scopes=`['hr_handbook']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- Top retrieved (vector): employee_handbook-001(v=0.7097), employee_handbook-002(v=0.5249), employee_handbook-005(v=0.396), employee_handbook-003(v=0.3669), employee_handbook-000(v=0.2561)
- Reranked order: employee_handbook-001(rr=7.471), employee_handbook-003(rr=-1.2123), employee_handbook-002(rr=-1.5463), employee_handbook-005(rr=-7.674), employee_handbook-004(rr=-9.317)
- **Answer:** twenty-six  (score=0.4774)
- Citations: Employee Handbook [employee_handbook-001] (vec=0.7097, rr=7.471)
- Latency (ms): classify=45.72, retrieve=61.48, rerank=505.0, qa=691.86, total=1304.34

### `hr-02` [PASS] — HR leave

**Query:** What is the minimum notice period required if I resign?
**Note:** Should route to hr_handbook (offboarding section).

- Detected: domain=`HR` (0.8829), intent=`offboarding` (0.7688), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['hr_handbook']` → Actual route=`policy` / scopes=`['hr_handbook']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- Top retrieved (vector): employee_handbook-005(v=0.7017), employee_handbook-002(v=0.4963), employee_handbook-003(v=0.4117), employee_handbook-001(v=0.3799), employee_handbook-004(v=0.3082)
- Reranked order: employee_handbook-005(rr=7.2454), employee_handbook-003(rr=-6.5838), employee_handbook-001(rr=-7.9315), employee_handbook-002(rr=-8.9103), employee_handbook-004(rr=-9.3595)
- **Answer:** thirty (30) calendar days  (score=0.9343)
- Citations: Employee Handbook [employee_handbook-005] (vec=0.7017, rr=7.2454)
- Latency (ms): classify=16.17, retrieve=19.12, rerank=337.43, qa=382.97, total=755.91

### `hr-03` [PASS] — HR leave

**Query:** How many days of privilege leave do I accrue every year?

- Detected: domain=`HR` (0.8868), intent=`leave_policy` (0.4324), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['hr_handbook']` → Actual route=`policy` / scopes=`['hr_handbook']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- Top retrieved (vector): employee_handbook-002(v=0.6711), employee_handbook-005(v=0.505), employee_handbook-003(v=0.3738), employee_handbook-001(v=0.3644), employee_handbook-004(v=0.2462)
- Reranked order: employee_handbook-002(rr=8.6912), employee_handbook-003(rr=4.6653), employee_handbook-001(rr=1.2337), employee_handbook-005(rr=-5.1351), employee_handbook-004(rr=-8.1667)
- **Answer:** eighteen  (score=0.512)
- Citations: Employee Handbook [employee_handbook-002] (vec=0.6711, rr=8.6912)
- Latency (ms): classify=13.14, retrieve=16.78, rerank=344.05, qa=374.84, total=748.97

### `hr-04` [PASS] — HR handbook

**Query:** What happens on day one of new employee onboarding?

- Detected: domain=`HR` (0.8326), intent=`onboarding` (0.9275), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['hr_handbook']` → Actual route=`policy` / scopes=`['hr_handbook']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- Top retrieved (vector): employee_handbook-004(v=0.4265), employee_handbook-000(v=0.337), employee_handbook-005(v=0.3204), employee_handbook-002(v=0.2633), employee_handbook-006(v=0.2474)
- Reranked order: employee_handbook-004(rr=7.5028), employee_handbook-005(rr=-6.891), employee_handbook-003(rr=-9.6844), employee_handbook-001(rr=-9.8747), employee_handbook-002(rr=-10.2318)
- **Answer:** complete identity verification, receive a laptop and access credentials  (score=0.056)
- Citations: Employee Handbook [employee_handbook-004] (vec=0.4265, rr=7.5028)
- Latency (ms): classify=13.45, retrieve=39.22, rerank=347.08, qa=390.12, total=790.07

### `hr-05` [PASS] — HR handbook

**Query:** How long is the probation period for new hires before confirmation?

- Detected: domain=`HR` (0.8102), intent=`onboarding` (0.8701), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['hr_handbook']` → Actual route=`policy` / scopes=`['hr_handbook']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- Top retrieved (vector): employee_handbook-004(v=0.6849), employee_handbook-005(v=0.4473), employee_handbook-001(v=0.3655), employee_handbook-002(v=0.3079), employee_handbook-003(v=0.2663)
- Reranked order: employee_handbook-004(rr=7.7744), employee_handbook-005(rr=-3.268), employee_handbook-001(rr=-4.7779), employee_handbook-002(rr=-7.1548), employee_handbook-003(rr=-7.747)
- **Answer:** six months  (score=0.8209)
- Citations: Employee Handbook [employee_handbook-004] (vec=0.6849, rr=7.7744)
- Latency (ms): classify=26.8, retrieve=19.51, rerank=347.98, qa=370.81, total=765.26

### `hr-06` [PASS] — HR travel

**Query:** What is the per diem allowance for domestic business travel?
**Note:** travel_policy intent -> hr_handbook per corpus_scopes.yaml.

- Detected: domain=`Administration` (0.7641), intent=`travel_policy` (0.7778), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['hr_handbook']` → Actual route=`policy` / scopes=`['hr_handbook']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- Top retrieved (vector): employee_handbook-007(v=0.6548), employee_handbook-000(v=0.3223), employee_handbook-002(v=0.2972), employee_handbook-008(v=0.204), employee_handbook-005(v=0.1939)
- Reranked order: employee_handbook-007(rr=6.2195), employee_handbook-002(rr=-10.0077), employee_handbook-003(rr=-10.7879), employee_handbook-001(rr=-11.0162), employee_handbook-004(rr=-11.2419)
- **Answer:** INR 1,500 per day  (score=0.6094)
- Citations: Employee Handbook [employee_handbook-007] (vec=0.6548, rr=6.2195)
- Latency (ms): classify=13.02, retrieve=28.52, rerank=342.98, qa=379.85, total=764.55

### `it-01` [PASS] — IT/ISMS security

**Query:** What is the minimum password length required by the security policy?

- Detected: domain=`IT` (0.9023), intent=`security_policy` (0.8108), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['it_isms']` → Actual route=`policy` / scopes=`['it_isms']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- Top retrieved (vector): corporate_information_security_policy-001(v=0.5424), isms_awareness_and_communication_plan-000(v=0.4048), corporate_information_security_policy-000(v=0.3762), isms_policy_manual-003(v=0.3276), isms_awareness_and_communication_plan-002(v=0.317)
- Reranked order: corporate_information_security_policy-001(rr=-3.3514), isms_awareness_and_communication_plan-000(rr=-4.9854), corporate_information_security_policy-000(rr=-7.4005), information_security_risk_management_standard-001(rr=-9.2959), isms_awareness_and_communication_plan-002(rr=-9.7059)
- **Answer:** at least twelve (12) characters  (score=0.3207)
- Citations: Corporate Information Security Policy [corporate_information_security_policy-001] (vec=0.5424, rr=-3.3514); Isms Awareness And Communication Plan [isms_awareness_and_communication_plan-000] (vec=0.4048, rr=-4.9854); Information Security Risk Management Standard [information_security_risk_management_standard-001] (vec=0.3111, rr=-9.2959)
- Latency (ms): classify=13.54, retrieve=19.5, rerank=556.05, qa=258.91, total=848.19

### `it-02` [PASS] — IT/ISMS security

**Query:** How often must employees complete information security awareness training?

- Detected: domain=`IT` (0.8224), intent=`security_policy` (0.7751), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['it_isms']` → Actual route=`policy` / scopes=`['it_isms']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- Top retrieved (vector): isms_awareness_and_communication_plan-000(v=0.8679), isms_awareness_and_communication_plan-002(v=0.6331), isms_awareness_and_communication_plan-001(v=0.44), isms_awareness_and_communication_plan-003(v=0.4246), corporate_information_security_policy-001(v=0.4076)
- Reranked order: isms_awareness_and_communication_plan-000(rr=10.3609), isms_awareness_and_communication_plan-002(rr=4.7102), corporate_information_security_policy-001(rr=0.2643), information_security_risk_management_standard-001(rr=-1.5643), isms_awareness_and_communication_plan-001(rr=-1.8395)
- **Answer:** within fifteen (15) days  (score=0.364)
- Citations: Isms Awareness And Communication Plan [isms_awareness_and_communication_plan-000] (vec=0.8679, rr=10.3609); Corporate Information Security Policy [corporate_information_security_policy-001] (vec=0.4076, rr=0.2643); Information Security Risk Management Standard [information_security_risk_management_standard-001] (vec=0.3431, rr=-1.5643)
- Latency (ms): classify=13.99, retrieve=18.94, rerank=509.47, qa=245.65, total=788.22

### `it-03` [PASS] — IT/ISMS security

**Query:** How is company data classified under the information security standard?

- Detected: domain=`IT` (0.7891), intent=`security_policy` (0.8503), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['it_isms']` → Actual route=`policy` / scopes=`['it_isms']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- Top retrieved (vector): corporate_information_security_policy-000(v=0.6319), information_security_classification_standard-000(v=0.5861), information_security_risk_management_standard-004(v=0.5294), information_security_risk_management_standard-000(v=0.517), information_security_classification_standard-004(v=0.4999)
- Reranked order: information_security_classification_standard-000(rr=2.1058), information_security_classification_standard-004(rr=1.8742), isms_policy_manual-000(rr=1.4953), isms_awareness_and_communication_plan-000(rr=0.6591), corporate_information_security_policy-000(rr=0.0648)
- **Answer:** Public, Internal, Confidential, and Restricted  (score=0.1471)
- Citations: Information Security Classification Standard [information_security_classification_standard-000] (vec=0.5861, rr=2.1058); Isms Policy Manual [isms_policy_manual-000] (vec=0.4776, rr=1.4953); Isms Awareness And Communication Plan [isms_awareness_and_communication_plan-000] (vec=0.4178, rr=0.6591); Corporate Information Security Policy [corporate_information_security_policy-000] (vec=0.6319, rr=0.0648)
- Latency (ms): classify=15.2, retrieve=19.53, rerank=515.47, qa=152.0, total=702.4

### `it-04` [FAIL] — IT/ISMS security

**Query:** What should I do immediately if I lose my company laptop?

- Detected: domain=`IT` (0.9031), intent=`asset_request` (0.8124), policy_gate_source=`API`
- Expected route=`policy` / scopes=`['it_isms']` → Actual route=`reject` / scopes=`[]` (route_pass=False, scope_pass=False)
- Reason: Intent 'asset_request' is not a Policy/extractive_qa route (source=API). Not handled by knowledge path.
- Latency (ms): classify=28.81, retrieve=0.0, rerank=0.0, qa=0.0, total=28.84

### `fin-01` [PASS] — Finance insurance (accident)

**Query:** What is the sum insured under the Group Personal Accident policy?
**Entities:** `{'insurance_type': 'accident'}`
**Note:** insurance_type slot should narrow finance_health_all -> finance_accident.

- Detected: domain=`Finance` (0.8423), intent=`insurance_policy` (0.686), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['finance_accident']` → Actual route=`policy` / scopes=`['finance_accident']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- Top retrieved (vector): gpa_renewal_policy-000(v=0.7469), gpa_renewal_policy-001(v=0.5386), gpa_renewal_policy-002(v=0.4016), gpa_renewal_policy-003(v=0.3792), gpa_renewal_policy-004(v=0.2327)
- Reranked order: gpa_renewal_policy-000(rr=9.4086), gpa_renewal_policy-001(rr=-2.2446), gpa_renewal_policy-002(rr=-8.2565), gpa_renewal_policy-003(rr=-10.9411), gpa_renewal_policy-004(rr=-11.1944)
- **Answer:** INR 10,00,000 per employee  (score=0.642)
- Citations: Gpa Renewal Policy [gpa_renewal_policy-000] (vec=0.7469, rr=9.4086)
- Latency (ms): classify=14.64, retrieve=19.32, rerank=114.08, qa=210.05, total=358.27

### `fin-02` [PASS] — Finance insurance (mediclaim)

**Query:** How do I get pre-authorization for a cashless hospitalization claim?
**Entities:** `{'insurance_type': 'mediclaim'}`

- Detected: domain=`Finance` (0.9384), intent=`claim_process` (0.727), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['finance_mediclaim']` → Actual route=`policy` / scopes=`['finance_mediclaim']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- Top retrieved (vector): volo_portal_claim_manual-000(v=0.5197), volo_portal_claim_manual-004(v=0.5079), group_mediclaim_policy-002(v=0.5048), volo_portal_claim_manual-001(v=0.4322), group_mediclaim_policy-000(v=0.3837)
- Reranked order: volo_portal_claim_manual-000(rr=3.5998), volo_portal_claim_manual-001(rr=3.2165), volo_portal_claim_manual-004(rr=-3.3147), group_mediclaim_policy-002(rr=-3.8577), volo_portal_claim_manual-002(rr=-9.6674)
- **Answer:** I found related policy documents, but could not extract a confident answer. Please rephrase or ask about a specific policy section.  (score=0.00238)
- Citations: Volo Portal Claim Manual [volo_portal_claim_manual-000] (vec=0.5197, rr=3.5998); Group Mediclaim Policy [group_mediclaim_policy-002] (vec=0.5048, rr=-3.8577)
- Latency (ms): classify=11.83, retrieve=15.71, rerank=202.96, qa=152.61, total=383.26

### `fin-03` [PASS] — Finance insurance (GTL)

**Query:** What is the life insurance cover amount under the Group Term Life policy?
**Entities:** `{'insurance_type': 'GTL'}`

- Detected: domain=`Finance` (0.9425), intent=`insurance_policy` (0.8751), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['finance_gtl']` → Actual route=`policy` / scopes=`['finance_gtl']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- Top retrieved (vector): gtl_policy-000(v=0.7008), gtl_policy-002(v=0.4536), gtl_policy-001(v=0.3487), gtl_policy-004(v=0.3382), gtl_policy-003(v=0.2239)
- Reranked order: gtl_policy-000(rr=8.1588), gtl_policy-001(rr=-7.1078), gtl_policy-002(rr=-7.6716), gtl_policy-004(rr=-9.5595), gtl_policy-003(rr=-11.364)
- **Answer:** 50,00,000 per employee  (score=0.6097)
- Citations: Gtl Policy [gtl_policy-000] (vec=0.7008, rr=8.1588)
- Latency (ms): classify=13.21, retrieve=32.27, rerank=96.92, qa=141.81, total=284.39

### `fin-04` [PASS] — Finance insurance (general)

**Query:** What health insurance coverage is provided to employees and their families?
**Note:** No insurance_type slot -> stays at broad finance_health_all scope.

- Detected: domain=`Finance` (0.8885), intent=`insurance_policy` (0.9193), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['finance_health_all']` → Actual route=`policy` / scopes=`['finance_health_all']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- Top retrieved (vector): group_mediclaim_policy-000(v=0.5934), gpa_renewal_policy-000(v=0.4605), group_mediclaim_policy-001(v=0.459), gtl_policy-000(v=0.3869), gtl_policy-002(v=0.3424)
- Reranked order: group_mediclaim_policy-000(rr=5.5727), gtl_policy-000(rr=-0.9802), gpa_renewal_policy-000(rr=-2.6441), gtl_policy-001(rr=-4.9186), gtl_policy-002(rr=-4.9739)
- **Answer:** marriage, childbirth, divorce  (score=0.2588)
- Citations: Group Mediclaim Policy [group_mediclaim_policy-000] (vec=0.5934, rr=5.5727); Gtl Policy [gtl_policy-000] (vec=0.3869, rr=-0.9802); Gpa Renewal Policy [gpa_renewal_policy-000] (vec=0.4605, rr=-2.6441)
- Latency (ms): classify=26.77, retrieve=18.82, rerank=397.87, qa=214.96, total=658.59

### `fin-05` [PASS] — Finance claim process

**Query:** How many days do I have to submit a reimbursement claim after hospital discharge?
**Note:** claim_process intent -> finance_health_all.

- Detected: domain=`Finance` (0.9501), intent=`claim_process` (0.5828), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['finance_health_all']` → Actual route=`policy` / scopes=`['finance_health_all']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- Top retrieved (vector): volo_portal_claim_manual-001(v=0.6523), gpa_renewal_policy-003(v=0.5114), volo_portal_claim_manual-002(v=0.4805), gtl_policy-003(v=0.4194), gtl_policy-002(v=0.4062)
- Reranked order: volo_portal_claim_manual-001(rr=8.952), gpa_renewal_policy-003(rr=2.4086), volo_portal_claim_manual-002(rr=-0.2526), gtl_policy-003(rr=-0.5882), volo_portal_claim_manual-003(rr=-1.5539)
- **Answer:** thirty (30) days  (score=0.2307)
- Citations: Volo Portal Claim Manual [volo_portal_claim_manual-001] (vec=0.6523, rr=8.952); Gpa Renewal Policy [gpa_renewal_policy-003] (vec=0.5114, rr=2.4086); Gtl Policy [gtl_policy-003] (vec=0.4194, rr=-0.5882)
- Latency (ms): classify=29.62, retrieve=18.02, rerank=412.83, qa=159.24, total=619.9

### `adv-01` [PASS] — Adversarial: API-style (should be gated off)

**Query:** What is my current leave balance for this year?
**Note:** leave_balance is source=API -> not handled by the knowledge/Policy route.

- Detected: domain=`HR` (0.8708), intent=`leave_balance` (0.8623), policy_gate_source=`API`
- Expected route=`reject` / scopes=`None` → Actual route=`reject` / scopes=`[]` (route_pass=True, scope_pass=True)
- Reason: Intent 'leave_balance' is not a Policy/extractive_qa route (source=API). Not handled by knowledge path.
- Latency (ms): classify=13.36, retrieve=0.0, rerank=0.0, qa=0.0, total=13.39

### `adv-02` [PASS] — Adversarial: fail-closed (no corpus)

**Query:** What is the process for claiming reimbursement of travel expenses?
**Note:** reimbursement_policy is Policy but intent_scopes maps to [] -> fail-closed.

- Detected: domain=`Finance` (0.7628), intent=`reimbursement_policy` (0.6926), policy_gate_source=`Policy`
- Expected route=`fail_closed` / scopes=`None` → Actual route=`fail_closed` / scopes=`[]` (route_pass=True, scope_pass=True)
- Reason: Policy intent 'reimbursement_policy' has no indexed corpus scopes (fail-closed).
- **Answer:** This policy topic is not available in the indexed knowledge corpus yet (fail-closed).  (score=None)
- Latency (ms): classify=13.23, retrieve=0.0, rerank=0.0, qa=0.0, total=13.26

### `adv-03` [PASS] — Adversarial: fail-closed (no corpus)

**Query:** What is the project policy for changing a project's assigned manager?
**Note:** project_policy is Policy but PMO has no indexed corpus -> fail-closed.

- Detected: domain=`PMO` (0.9219), intent=`project_policy` (0.6546), policy_gate_source=`Policy`
- Expected route=`fail_closed` / scopes=`None` → Actual route=`fail_closed` / scopes=`[]` (route_pass=True, scope_pass=True)
- Reason: Policy intent 'project_policy' has no indexed corpus scopes (fail-closed).
- **Answer:** This policy topic is not available in the indexed knowledge corpus yet (fail-closed).  (score=None)
- Latency (ms): classify=26.98, retrieve=0.0, rerank=0.0, qa=0.0, total=27.01

### `adv-04` [PASS] — Adversarial: non-policy chit-chat (should be gated off)

**Query:** Thanks a lot, that's all I needed for now!
**Note:** thanks is source=Hybrid -> not handled by the knowledge/Policy route.

- Detected: domain=`General` (0.9092), intent=`thanks` (0.9309), policy_gate_source=`Hybrid`
- Expected route=`reject` / scopes=`None` → Actual route=`reject` / scopes=`[]` (route_pass=True, scope_pass=True)
- Reason: Intent 'thanks' is not a Policy/extractive_qa route (source=Hybrid). Not handled by knowledge path.
- Latency (ms): classify=12.57, retrieve=0.0, rerank=0.0, qa=0.0, total=12.6

### `adv-05` [PASS] — Adversarial: in-scope route, no good matching content

**Query:** What is the company's dress code policy for the office?
**Note:** handbook_query -> hr_handbook resolves and retrieval runs, but the synthetic corpus has no dress-code content, so this exercises the low-QA-confidence 'could not extract a confident answer' path rather than a real answer.

- Detected: domain=`HR` (0.873), intent=`handbook_query` (0.8785), policy_gate_source=`Policy`
- Expected route=`policy` / scopes=`['hr_handbook']` → Actual route=`policy` / scopes=`['hr_handbook']` (route_pass=True, scope_pass=True)
- Reason: Policy intent with resolved corpus scopes
- Top retrieved (vector): employee_handbook-000(v=0.4143), employee_handbook-007(v=0.302), employee_handbook-008(v=0.2834), employee_handbook-002(v=0.1996), employee_handbook-006(v=0.1934)
- Reranked order: employee_handbook-000(rr=-6.7501), employee_handbook-003(rr=-10.5895), employee_handbook-007(rr=-10.7206), employee_handbook-008(rr=-10.7364), employee_handbook-001(rr=-10.7812)
- **Answer:** I found related policy documents, but could not extract a confident answer. Please rephrase or ask about a specific policy section.  (score=4e-06)
- Citations: Employee Handbook [employee_handbook-000] (vec=0.4143, rr=-6.7501)
- Latency (ms): classify=12.72, retrieve=19.4, rerank=327.36, qa=370.87, total=730.51
