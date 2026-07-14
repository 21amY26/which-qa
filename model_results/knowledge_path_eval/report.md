# Knowledge Path Eval Report

Generated: 2026-07-13T09:21:19.024072+00:00

## Summary metrics

- Queries: **26**
- Overall pass rate: **0.7308**
- Intent accuracy: **0.8077**
- Route accuracy: **0.8462**
- Scope correctness: **0.7727**
- Retrieval keyword hit rate: **1.0**
- QA answer keyword hit rate: **0.7692**

### Latency (ms)

| Stage | mean | p50 | p95 | n |
|---|---:|---:|---:|---:|
| classify_ms | 16.87 | 15.31 | 18.28 | 26 |
| retrieve_ms | 327.69 | 20.25 | 24.05 | 26 |
| rerank_ms | 69.82 | 70.68 | 149.49 | 26 |
| qa_ms | 92.35 | 116.79 | 217.7 | 26 |
| total_ms | 865.68 | 224.77 | 373.58 | 26 |

### Per-category

- **HR**: n=10, pass=0.7, intent=0.9, route=0.9
- **IT**: n=5, pass=0.4, intent=0.4, route=0.6
- **Finance**: n=5, pass=0.8, intent=0.8, route=0.8
- **reject**: n=6, pass=1.0, intent=1.0, route=1.0

## Sample Q → A + citations

### hr-maternity-01: What is the maternity leave policy?

- Intent: `leave_policy` (conf=0.8703)
- Scopes: `['hr_handbook']`
- Answer: the Maternity Benefit Act
- Answer score: 0.0801
- Timings: `{'classify_ms': 52.54, 'retrieve_ms': 8194.49, 'rerank_ms': 191.3, 'qa_ms': 226.59, 'total_ms': 17994.43}`
- Citations:
  - **V2Solutions HR Global Employee Handbook Ver2.0** (`HR/V2Solutions_HR_Global_Employee_Handbook _Ver2.0_HR_5_2026_05_04.pdf`) rerank=3.4546 vector=0.6771
    - excerpt: Maternity Leave: Eligible female employees are entitled to 26 weeks of maternity leave as per the Maternity Benefit Act. Of these, up to 8 weeks may be taken before the expected delivery date and the 

### hr-paternity-01: How many paternity leave days do I get?

- Intent: `leave_policy` (conf=0.4262)
- Scopes: `['hr_handbook']`
- Answer: 5
- Answer score: 0.7326
- Timings: `{'classify_ms': 15.93, 'retrieve_ms': 20.61, 'rerank_ms': 134.51, 'qa_ms': 158.26, 'total_ms': 329.5}`
- Citations:
  - **V2Solutions HR Global Employee Handbook Ver2.0** (`HR/V2Solutions_HR_Global_Employee_Handbook _Ver2.0_HR_5_2026_05_04.pdf`) rerank=7.045 vector=0.7415
    - excerpt: Paternity Leave: Eligible male employees may take 5 working days of paternity leave within 3 months of the child's birth or adoption. Paternity leave is paid and does not deduct from annual privilege 

### hr-annual-leave-01: How many privilege leave days accrue per year?

- Intent: `leave_policy` (conf=0.3977)
- Scopes: `['hr_handbook']`
- Answer: 18 days
- Answer score: 0.5601
- Timings: `{'classify_ms': 16.39, 'retrieve_ms': 22.43, 'rerank_ms': 140.63, 'qa_ms': 154.29, 'total_ms': 333.92}`
- Citations:
  - **V2Solutions HR Global Employee Handbook Ver2.0** (`HR/V2Solutions_HR_Global_Employee_Handbook _Ver2.0_HR_5_2026_05_04.pdf`) rerank=9.6274 vector=0.7477
    - excerpt: Annual Privilege Leave (PL): Full-time employees accrue 18 days of privilege leave per calendar year. Leave must be applied through the HRMS portal and approved by the reporting manager. A maximum of 

### hr-maternity-typo-01: what is the maternity leave policey

- Intent: `leave_policy` (conf=0.8642)
- Scopes: `['hr_handbook']`
- Answer: Eligible female employees are entitled to 26 weeks of maternity leave
- Answer score: 0.0389
- Timings: `{'classify_ms': 15.43, 'retrieve_ms': 22.04, 'rerank_ms': 131.42, 'qa_ms': 156.02, 'total_ms': 325.13}`
- Citations:
  - **V2Solutions HR Global Employee Handbook Ver2.0** (`HR/V2Solutions_HR_Global_Employee_Handbook _Ver2.0_HR_5_2026_05_04.pdf`) rerank=-0.9137 vector=0.6392
    - excerpt: Maternity Leave: Eligible female employees are entitled to 26 weeks of maternity leave as per the Maternity Benefit Act. Of these, up to 8 weeks may be taken before the expected delivery date and the 

### hr-onboarding-01: What happens on day one of onboarding?

- Intent: `onboarding` (conf=0.9183)
- Scopes: `['hr_handbook']`
- Answer: employees complete I-9 or local identity verification, receive laptop and access credentials
- Answer score: 0.0368
- Timings: `{'classify_ms': 14.57, 'retrieve_ms': 24.06, 'rerank_ms': 147.96, 'qa_ms': 191.04, 'total_ms': 377.87}`
- Citations:
  - **V2Solutions HR Global Employee Handbook Ver2.0** (`HR/V2Solutions_HR_Global_Employee_Handbook _Ver2.0_HR_5_2026_05_04.pdf`) rerank=6.3802 vector=0.4353
    - excerpt: New Hire Onboarding: On day one, employees complete I-9 or local identity verification, receive laptop and access credentials, and attend a mandatory orientation covering the code of conduct and infor

### hr-offboarding-01: What is the resignation notice period?

- Intent: `offboarding` (conf=0.8768)
- Scopes: `['hr_handbook']`
- Answer: 30 calendar days
- Answer score: 0.9675
- Timings: `{'classify_ms': 17.16, 'retrieve_ms': 23.99, 'rerank_ms': 150.0, 'qa_ms': 162.35, 'total_ms': 353.69}`
- Citations:
  - **V2Solutions HR Global Employee Handbook Ver2.0** (`HR/V2Solutions_HR_Global_Employee_Handbook _Ver2.0_HR_5_2026_05_04.pdf`) rerank=5.3324 vector=0.6965
    - excerpt: Resignation and Offboarding: Employees must provide a written resignation with a minimum notice period of 30 calendar days unless otherwise stated in the employment contract. Exit clearance requires r

### hr-handbook-01: What sections does the employee handbook cover?

- Intent: `handbook_query` (conf=0.7732)
- Scopes: `['hr_handbook']`
- Answer: Asset Management sections
- Answer score: 0.0148
- Timings: `{'classify_ms': 14.04, 'retrieve_ms': 24.02, 'rerank_ms': 137.59, 'qa_ms': 168.04, 'total_ms': 343.87}`
- Citations:
  - **V2Solutions HR Global Employee Handbook Ver2.0** (`HR/V2Solutions_HR_Global_Employee_Handbook _Ver2.0_HR_5_2026_05_04.pdf`) rerank=8.5271 vector=0.5753
    - excerpt: Company Overview: V2 Solutions is organized into Delivery, HR, Finance, IT, and PMO functions. The employee handbook covers Company Overview, HR Policy Handbook, IT Policy Handbook (summary), and Asse

### hr-performance-01: How often are performance reviews conducted?

- Intent: `performance_policy` (conf=0.822)
- Scopes: `['hr_handbook']`
- Answer: twice a year
- Answer score: 0.6904
- Timings: `{'classify_ms': 17.72, 'retrieve_ms': 23.38, 'rerank_ms': 136.13, 'qa_ms': 154.09, 'total_ms': 331.5}`
- Citations:
  - **V2Solutions HR Global Employee Handbook Ver2.0** (`HR/V2Solutions_HR_Global_Employee_Handbook _Ver2.0_HR_5_2026_05_04.pdf`) rerank=9.2094 vector=0.6763
    - excerpt: Performance Management: Formal performance reviews are conducted twice a year in April and October. Goals are set in the HRMS at the start of each half-year. Employees rated Below Expectations may be 

## Failures

- `hr-maternity-01` (HR): What is the maternity leave policy?
  - answer keywords missing: ['26 weeks'] | answer='the Maternity Benefit Act'
  - predicted: intent=leave_policy route=policy

- `hr-onboarding-01` (HR): What happens on day one of onboarding?
  - answer keywords missing: ['orientation'] | answer='employees complete I-9 or local identity verification, receive laptop and access credentials'
  - predicted: intent=onboarding route=policy

- `hr-hinglish-01` (HR): maternity leave kitne weeks milte hain?
  - intent: expected=leave_policy got=leave_application
  - route: expected=policy got=reject
  - scope: expected=['hr_handbook'] got=[]
  - predicted: intent=leave_application route=reject

- `it-mfa-01` (IT): Is MFA required for VPN according to the information security policy?
  - intent: expected=security_policy got=vpn_help
  - route: expected=policy got=reject
  - scope: expected=['it_isms'] got=[]
  - predicted: intent=vpn_help route=reject

- `it-classification-01` (IT): What are the data classification levels in ISMS?
  - intent: expected=security_policy got=project_policy
  - route: expected=policy got=fail_closed
  - scope: expected=['it_isms'] got=[]
  - predicted: intent=project_policy route=fail_closed

- `it-awareness-01` (IT): When must new joiners complete ISMS awareness training?
  - intent: expected=security_policy got=onboarding
  - scope: expected=['it_isms'] got=['hr_handbook']
  - answer keywords missing: ['15 days'] | answer='On day one'
  - predicted: intent=onboarding route=policy

- `fin-gpa-typo-01` (Finance): wat is gpa accident cover amount
  - intent: expected=insurance_policy got=payslip
  - route: expected=policy got=reject
  - scope: expected=['finance_health_all'] got=[]
  - predicted: intent=payslip route=reject
