# Intent / Domain Classifier — Evaluation Report

Computed on **real trained weights** (`model_results/minilm_multitask_results/minilm_multitask/`) against the **real labeled eval set** (`data/generated/intents_eval.jsonl`, 2880 examples). No synthetic data involved — these numbers are trustworthy as-is.

## Overall

| Metric | Domain | Intent |
|---|---|---|
| Accuracy | 0.9899 | 0.9639 |
| Macro F1 | 0.9907 | 0.9642 |
| Weighted F1 | 0.9899 | 0.9640 |
| Macro precision | 0.9910 | 0.9644 |
| Macro recall | 0.9905 | 0.9648 |

## Latency & Throughput (single-sample CPU inference)

| Stat | Value |
|---|---|
| mean_ms | 12.513 |
| p50_ms | 11.93 |
| p95_ms | 15.16 |
| p99_ms | 26.16 |
| min_ms | 8.63 |
| max_ms | 233.07 |
| throughput_per_sec | 79.92 |

## Per-domain accuracy / F1

| Domain | Support | Precision | Recall | F1 |
|---|---|---|---|---|
| Administration | 352 | 1.0000 | 0.9830 | 0.9914 |
| Finance | 538 | 0.9925 | 0.9888 | 0.9907 |
| General | 359 | 0.9972 | 0.9944 | 0.9958 |
| HR | 722 | 0.9820 | 0.9834 | 0.9827 |
| IT | 556 | 0.9911 | 0.9964 | 0.9937 |
| PMO | 353 | 0.9832 | 0.9972 | 0.9902 |

## Per-intent accuracy / F1

| Intent | Support | Precision | Recall | F1 |
|---|---|---|---|---|
| handbook_query | 75 | 0.9714 | 0.9067 | 0.9379 |
| claim_process | 71 | 0.9459 | 0.9859 | 0.9655 |
| help | 70 | 0.9429 | 0.9429 | 0.9429 |
| insurance_policy | 70 | 0.9853 | 0.9571 | 0.9710 |
| software_request | 70 | 0.9859 | 1.0000 | 0.9929 |
| attendance | 68 | 0.9848 | 0.9559 | 0.9701 |
| employee_profile | 68 | 0.9118 | 0.9118 | 0.9118 |
| security_policy | 68 | 0.9143 | 0.9412 | 0.9275 |
| access_request | 66 | 1.0000 | 0.9091 | 0.9524 |
| asset_request | 65 | 0.9844 | 0.9692 | 0.9767 |
| performance_policy | 65 | 0.9839 | 0.9385 | 0.9606 |
| software_issue | 65 | 1.0000 | 0.9846 | 0.9922 |
| leave_balance | 64 | 0.9692 | 0.9844 | 0.9767 |
| clarification | 63 | 1.0000 | 0.9365 | 0.9672 |
| timesheet_status | 63 | 1.0000 | 0.9683 | 0.9839 |
| office_facility | 62 | 0.9516 | 0.9516 | 0.9516 |
| project_assignment | 62 | 0.9672 | 0.9516 | 0.9593 |
| reimbursement_status | 61 | 0.9649 | 0.9016 | 0.9322 |
| thanks | 61 | 0.9500 | 0.9344 | 0.9421 |
| travel_policy | 61 | 1.0000 | 0.9344 | 0.9661 |
| cafeteria | 59 | 0.9661 | 0.9661 | 0.9661 |
| claim_status | 59 | 0.8730 | 0.9322 | 0.9016 |
| office_timings | 59 | 1.0000 | 0.9661 | 0.9828 |
| project_policy | 59 | 1.0000 | 1.0000 | 1.0000 |
| tax_documents | 59 | 1.0000 | 0.9831 | 0.9915 |
| timesheet_submission | 59 | 0.9672 | 1.0000 | 0.9833 |
| account_unlock | 58 | 0.9355 | 1.0000 | 0.9667 |
| chitchat | 58 | 0.9828 | 0.9828 | 0.9828 |
| leave_application | 58 | 0.9831 | 1.0000 | 0.9915 |
| parking | 58 | 1.0000 | 1.0000 | 1.0000 |
| greeting | 57 | 0.9016 | 0.9649 | 0.9322 |
| holiday_calendar | 57 | 0.9655 | 0.9825 | 0.9739 |
| reimbursement_policy | 57 | 1.0000 | 0.9825 | 0.9912 |
| resource_allocation | 57 | 0.9661 | 1.0000 | 0.9828 |
| vpn_help | 57 | 0.9032 | 0.9825 | 0.9412 |
| organization_structure | 56 | 0.9636 | 0.9464 | 0.9550 |
| payroll_schedule | 56 | 0.9825 | 1.0000 | 0.9912 |
| payslip | 56 | 1.0000 | 0.9821 | 0.9910 |
| offboarding | 55 | 0.9643 | 0.9818 | 0.9730 |
| reporting_manager | 55 | 0.8814 | 0.9455 | 0.9123 |
| hardware_issue | 54 | 0.9643 | 1.0000 | 0.9818 |
| password_reset | 53 | 0.9231 | 0.9057 | 0.9143 |
| project_details | 53 | 0.9815 | 1.0000 | 0.9907 |
| visitor_pass | 53 | 1.0000 | 1.0000 | 1.0000 |
| onboarding | 52 | 0.9434 | 0.9615 | 0.9524 |
| fallback | 50 | 0.9592 | 0.9400 | 0.9495 |
| leave_policy | 49 | 0.8889 | 0.9796 | 0.9320 |
| salary | 49 | 0.9792 | 0.9592 | 0.9691 |

## Top confused intent pairs (true → predicted)

| True | Predicted | Count |
|---|---|---|
| reimbursement_status | claim_status | 6 |
| access_request | vpn_help | 5 |
| handbook_query | security_policy | 4 |
| password_reset | account_unlock | 4 |
| security_policy | password_reset | 4 |
| employee_profile | reporting_manager | 3 |
| organization_structure | reporting_manager | 3 |
| thanks | greeting | 3 |
| attendance | employee_profile | 2 |
| claim_status | reimbursement_status | 2 |
| clarification | greeting | 2 |
| greeting | thanks | 2 |
| handbook_query | leave_policy | 2 |
| help | leave_balance | 2 |
| office_facility | cafeteria | 2 |
| timesheet_status | timesheet_submission | 2 |
| travel_policy | office_facility | 2 |
| access_request | claim_process | 1 |
| asset_request | employee_profile | 1 |
| asset_request | hardware_issue | 1 |

## Confidence calibration (intent head)

Mean accuracy of predictions whose top-intent confidence falls in each bucket. Well-calibrated confidence should track roughly with the bin range.

| Confidence bin | Count | Accuracy |
|---|---|---|
| [0.0, 0.1) | 0 | n/a (0 samples) |
| [0.1, 0.2) | 3 | 0.0000 |
| [0.2, 0.3) | 28 | 0.4643 |
| [0.3, 0.4) | 40 | 0.6250 |
| [0.4, 0.5) | 65 | 0.6154 |
| [0.5, 0.6) | 86 | 0.8140 |
| [0.6, 0.7) | 172 | 0.9186 |
| [0.7, 0.8) | 338 | 0.9822 |
| [0.8, 0.9) | 1336 | 0.9925 |
| [0.9, 1.0) | 812 | 1.0000 |

## Plots

- `eval_results/intent_confusion_matrix_domain.png` — 6x6 domain confusion matrix heatmap
- `eval_results/intent_per_intent_f1.png` — per-intent F1 bar chart (all 48 intents)
