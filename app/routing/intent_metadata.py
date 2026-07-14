"""INTENT_METADATA — routing gate for API vs Policy vs Hybrid intents.

Copied from scripts/enrich_master_dataset.py (source of truth for enrichment).
"""

from __future__ import annotations

INTENT_METADATA: dict[str, dict] = {
    # ────────────────────────────────── HR ──────────────────────────────────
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
    "leave_policy": {
        "api_name": None,
        "required_slots": ["policy_name"],
        "source": "Policy",
        "response_type": "extractive_qa",
        "slot_sources": {
            "policy_name": "user",
        },
    },
    "leave_application": {
        "api_name": "submit_leave_request",
        "required_slots": ["leave_type", "date"],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
            "leave_type": "user",
            "date": "user",
        },
    },
    "holiday_calendar": {
        "api_name": "get_holidays",
        "required_slots": ["month"],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "month": "user",
        },
    },
    "attendance": {
        "api_name": "get_attendance",
        "required_slots": ["month"],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
            "month": "user",
        },
    },
    "employee_profile": {
        "api_name": "get_employee_profile",
        "required_slots": [],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
        },
    },
    "reporting_manager": {
        "api_name": "get_reporting_manager",
        "required_slots": [],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
        },
    },
    "organization_structure": {
        "api_name": "get_organization_structure",
        "required_slots": ["employee_id"],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "user",
        },
    },
    "onboarding": {
        "api_name": None,
        "required_slots": ["document_name"],
        "source": "Policy",
        "response_type": "extractive_qa",
        "slot_sources": {
            "document_name": "system",
        },
    },
    "offboarding": {
        "api_name": None,
        "required_slots": ["policy_name"],
        "source": "Policy",
        "response_type": "extractive_qa",
        "slot_sources": {
            "policy_name": "system",
        },
    },
    "handbook_query": {
        "api_name": None,
        "required_slots": ["handbook_section"],
        "source": "Policy",
        "response_type": "extractive_qa",
        "slot_sources": {
            "handbook_section": "user",
        },
    },
    "performance_policy": {
        "api_name": None,
        "required_slots": ["policy_name"],
        "source": "Policy",
        "response_type": "extractive_qa",
        "slot_sources": {
            "policy_name": "system",
        },
    },
    # ────────────────────────────────── Finance ──────────────────────────────
    "salary": {
        "api_name": "get_salary",
        "required_slots": [],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
        },
    },
    "payslip": {
        "api_name": "get_payslip",
        "required_slots": ["payslip_month"],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
            "payslip_month": "user",
        },
    },
    "reimbursement_status": {
        "api_name": "get_reimbursement_status",
        "required_slots": ["claim_id"],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
            "claim_id": "user",
        },
    },
    "reimbursement_policy": {
        "api_name": None,
        "required_slots": ["policy_name"],
        "source": "Policy",
        "response_type": "extractive_qa",
        "slot_sources": {
            "policy_name": "system",
        },
    },
    "insurance_policy": {
        "api_name": None,
        "required_slots": ["insurance_type"],
        "source": "Policy",
        "response_type": "extractive_qa",
        "slot_sources": {
            "insurance_type": "user",
        },
    },
    "claim_status": {
        "api_name": "get_claim_status",
        "required_slots": ["claim_id"],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
            "claim_id": "user",
        },
    },
    "claim_process": {
        "api_name": None,
        "required_slots": ["claim_type"],
        "source": "Policy",
        "response_type": "extractive_qa",
        "slot_sources": {
            "claim_type": "user",
        },
    },
    "tax_documents": {
        "api_name": "get_tax_documents",
        "required_slots": ["tax_document"],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
            "tax_document": "user",
        },
    },
    "payroll_schedule": {
        "api_name": "get_payroll_schedule",
        "required_slots": [],
        "source": "API",
        "response_type": "template",
        "slot_sources": {},
    },
    # ────────────────────────────────── IT ──────────────────────────────────
    "asset_request": {
        "api_name": "request_asset",
        "required_slots": ["device_type"],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
            "device_type": "user",
        },
    },
    "software_request": {
        "api_name": "request_software",
        "required_slots": ["software_name"],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
            "software_name": "user",
        },
    },
    "access_request": {
        "api_name": "request_access",
        "required_slots": ["application_name", "access_role"],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
            "application_name": "user",
            "access_role": "user",
        },
    },
    "vpn_help": {
        "api_name": "get_vpn_troubleshooting",
        "required_slots": ["operating_system"],
        "source": "Hybrid",
        "response_type": "slm",
        "slot_sources": {
            "operating_system": "user",
        },
    },
    "password_reset": {
        "api_name": "reset_password",
        "required_slots": [],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
        },
    },
    "account_unlock": {
        "api_name": "unlock_account",
        "required_slots": [],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
        },
    },
    "hardware_issue": {
        "api_name": "report_hardware_issue",
        "required_slots": ["device_type"],
        "source": "Hybrid",
        "response_type": "slm",
        "slot_sources": {
            "employee_id": "auth_context",
            "device_type": "user",
        },
    },
    "software_issue": {
        "api_name": "report_software_issue",
        "required_slots": ["software_name"],
        "source": "Hybrid",
        "response_type": "slm",
        "slot_sources": {
            "employee_id": "auth_context",
            "software_name": "user",
        },
    },
    "security_policy": {
        "api_name": None,
        "required_slots": ["policy_name"],
        "source": "Policy",
        "response_type": "extractive_qa",
        "slot_sources": {
            "policy_name": "system",
        },
    },
    # ────────────────────────────────── PMO ──────────────────────────────────
    "project_assignment": {
        "api_name": "get_project_assignment",
        "required_slots": [],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
        },
    },
    "project_details": {
        "api_name": "get_project_details",
        "required_slots": ["project_code"],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "project_code": "user",
        },
    },
    "resource_allocation": {
        "api_name": "get_resource_allocation",
        "required_slots": [],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
        },
    },
    "timesheet_status": {
        "api_name": "get_timesheet_status",
        "required_slots": ["timesheet_period"],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
            "timesheet_period": "user",
        },
    },
    "timesheet_submission": {
        "api_name": "submit_timesheet",
        "required_slots": ["timesheet_period"],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
            "timesheet_period": "user",
        },
    },
    "project_policy": {
        "api_name": None,
        "required_slots": ["policy_name"],
        "source": "Policy",
        "response_type": "extractive_qa",
        "slot_sources": {
            "policy_name": "system",
        },
    },
    # ────────────────────────────────── Administration ──────────────────────
    "travel_policy": {
        "api_name": None,
        "required_slots": ["travel_type"],
        "source": "Policy",
        "response_type": "extractive_qa",
        "slot_sources": {
            "travel_type": "user",
        },
    },
    "office_facility": {
        "api_name": "book_facility",
        "required_slots": ["meeting_room"],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "meeting_room": "user",
        },
    },
    "parking": {
        "api_name": "get_parking_info",
        "required_slots": [],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
        },
    },
    "visitor_pass": {
        "api_name": "request_visitor_pass",
        "required_slots": ["visitor_name"],
        "source": "API",
        "response_type": "template",
        "slot_sources": {
            "employee_id": "auth_context",
            "visitor_name": "user",
        },
    },
    "office_timings": {
        "api_name": "get_office_timings",
        "required_slots": [],
        "source": "API",
        "response_type": "template",
        "slot_sources": {},
    },
    "cafeteria": {
        "api_name": "get_cafeteria_menu",
        "required_slots": [],
        "source": "API",
        "response_type": "template",
        "slot_sources": {},
    },
    # ────────────────────────────────── General ──────────────────────────────
    "greeting": {
        "api_name": None,
        "required_slots": [],
        "source": "Hybrid",
        "response_type": "slm",
        "slot_sources": {},
    },
    "thanks": {
        "api_name": None,
        "required_slots": [],
        "source": "Hybrid",
        "response_type": "slm",
        "slot_sources": {},
    },
    "help": {
        "api_name": None,
        "required_slots": [],
        "source": "Hybrid",
        "response_type": "slm",
        "slot_sources": {},
    },
    "clarification": {
        "api_name": None,
        "required_slots": [],
        "source": "Hybrid",
        "response_type": "slm",
        "slot_sources": {},
    },
    "fallback": {
        "api_name": None,
        "required_slots": [],
        "source": "Hybrid",
        "response_type": "slm",
        "slot_sources": {},
    },
    "chitchat": {
        "api_name": None,
        "required_slots": [],
        "source": "Hybrid",
        "response_type": "slm",
        "slot_sources": {},
    },
}


def is_policy_intent(intent: str) -> bool:
    meta = INTENT_METADATA.get(intent)
    if not meta:
        return False
    return meta.get("source") == "Policy" and meta.get("response_type") == "extractive_qa"
