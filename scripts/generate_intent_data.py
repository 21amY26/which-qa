"""
Generate synthetic HR / Enterprise chatbot intent training dataset.

48 intents across 6 domains × 300 examples = 14,400 total utterances.

Variation axes per example:
  • Clean formal English
  • Colloquial / casual phrasing
  • Indian English + Hinglish (Hindi–English code-switching)
  • Slangs & acronyms  (pls, BTW, ASAP, FYI, WFH, OOO, ty, thx, u, r, ur)
  • Common typos / spelling mistakes
  • Grammar errors  (missing articles, wrong tense, subject–verb disagreement)
  • Filler words, urgency markers, emoji-free emoticons

Output
------
  data/generated/intents_train.jsonl   (80 %)
  data/generated/intents_eval.jsonl    (20 %)

Each line: {"text": "...", "intent": "...", "domain": "..."}

Usage
-----
  python scripts/generate_intent_data.py
"""

from __future__ import annotations

import json
import os
import random
import re
from pathlib import Path

random.seed(42)

# ─────────────────────────────────────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────────────────────────────────────
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "generated"
EXAMPLES_PER_INTENT = 300
TRAIN_RATIO = 0.80

# ─────────────────────────────────────────────────────────────────────────────
# Slot value banks
# ─────────────────────────────────────────────────────────────────────────────
SLOTS: dict[str, list[str]] = {
    "leave_type": [
        "annual leave", "casual leave", "sick leave", "AL", "CL", "SL", "PL",
        "PTO", "paid leave", "earned leave", "EL", "vacation days", "maternity leave",
        "paternity leave", "comp-off", "earned leave",
    ],
    "leave_count": [
        "3 days", "a week", "2 days", "5 days", "a day", "tomorrow",
        "Monday", "next Friday", "this Friday", "next week",
    ],
    "name": [
        "John", "Raj", "Sarah", "Priya", "Mike", "Anita", "Ravi",
        "the team", "my team", "the manager",
    ],
    "project": [
        "Project Alpha", "the new project", "the current project",
        "this sprint", "Project Delta", "the main engagement",
        "the client project", "Project Phoenix",
    ],
    "month": [
        "June", "July", "April", "last month", "this month",
        "March", "Q2", "Q3", "last quarter",
    ],
    "software": [
        "Visual Studio", "VS Code", "Slack", "Zoom", "Jira",
        "Confluence", "MS Teams", "Adobe Acrobat", "Python",
        "IntelliJ", "Postman",
    ],
    "hardware": [
        "laptop", "mouse", "keyboard", "monitor", "headset",
        "charger", "docking station", "webcam", "USB hub",
    ],
    "system": [
        "Jira", "GitHub", "Azure DevOps", "SAP", "Workday",
        "Salesforce", "Confluence", "SharePoint", "ServiceNow",
    ],
    "greeting_word": [
        "Hi", "Hey", "Hello", "Hii", "Heyyy", "hi there", "Hey there",
        "Good morning", "Howdy", "Yo",
    ],
}


def fill_slots(template: str) -> str:
    """Replace all {slot_name} placeholders with a random slot value."""
    for slot, values in SLOTS.items():
        if f"{{{slot}}}" in template:
            template = template.replace(f"{{{slot}}}", random.choice(values))
    return template


# ─────────────────────────────────────────────────────────────────────────────
# Noise / augmentation helpers
# ─────────────────────────────────────────────────────────────────────────────

COMMON_TYPOS: dict[str, list[str]] = {
    "leave": ["leve", "leav", "leaev", "laeve"],
    "balance": ["blance", "balence", "balnce"],
    "salary": ["sallary", "salry", "salay"],
    "password": ["passord", "pasword", "paswrod"],
    "attendance": ["attendence", "atendance", "attandence"],
    "reimbursement": ["reimbersment", "reimbursment", "rembursement"],
    "insurance": ["insurence", "insurnace", "insuranec"],
    "manager": ["manger", "managr", "maneger"],
    "timesheet": ["timeshhet", "timsheet", "timesheat"],
    "policy": ["polcy", "policey", "polisy"],
    "holiday": ["holday", "holidya", "holliday"],
    "resignation": ["resgnation", "resignaton"],
    "appraisal": ["apprisal", "aprasial"],
    "laptop": ["laptoop", "laptp"],
    "account": ["acount", "accout"],
    "request": ["requst", "rquest", "requast"],
    "approved": ["apporved", "aproved", "approvd"],
    "payslip": ["payslp", "paysip", "paysllip"],
    "project": ["projct", "proejct", "poject"],
    "allocation": ["alocation", "allocaton"],
    "facility": ["facilty", "faciliti"],
    "cafeteria": ["cafetria", "cafetaria"],
    "visitor": ["vistor", "vistior"],
    "parking": ["parkin", "pakring"],
    "process": ["procss", "prosess"],
    "documents": ["documets", "doucments"],
    "available": ["avaiable", "availble"],
    "performance": ["performace", "performnce"],
    "profile": ["proflie", "proifle"],
    "software": ["sofware", "softwar"],
    "hardware": ["hardwre", "hardwar"],
    "schedule": ["schdule", "schedual"],
    "tomorrow": ["tommorow", "tomorow", "tomorrw"],
    "information": ["infomation", "informaton"],
    "certificate": ["certifcate", "certiifcate"],
    "application": ["applicaton", "applcation"],
    "organization": ["organisaton", "organiztion"],
}

SLANG_REPLACEMENTS: list[tuple[str, list[str]]] = [
    (r"\bplease\b", ["pls", "plz", "plss"]),
    (r"\byou\b", ["u"]),
    (r"\byour\b", ["ur", "ur"]),
    (r"\bare\b", ["r"]),
    (r"\bwant to\b", ["wanna", "wnt to"]),
    (r"\bgoing to\b", ["gonna"]),
    (r"\bbecause\b", ["coz", "cuz", "bc"]),
    (r"\binformation\b", ["info"]),
    (r"\bdocuments?\b", ["docs", "doc"]),
    (r"\bmanager\b", ["mgr"]),
    (r"\bas soon as possible\b", ["ASAP", "asap"]),
    (r"\bI am\b", ["I'm", "im"]),
    (r"\bI have\b", ["I've", "ive"]),
    (r"\bwhat is\b", ["whats", "wats"]),
    (r"\bcan you\b", ["can u", "cud u"]),
    (r"\bapplication\b", ["app"]),
    (r"\bthank you\b", ["thx", "thnx", "ty"]),
    (r"\bthanks\b", ["thx", "ty"]),
    (r"\band\b", ["&", "n"]),
    (r"\bfor\b", ["4"]),
    (r"\bwith\b", ["w/"]),
    (r"\bwithout\b", ["w/o"]),
    (r"\bokay\b", ["ok", "k"]),
    (r"\bright\b", ["ryt"]),
    (r"\bright now\b", ["rn"]),
    (r"\bby the way\b", ["btw"]),
    (r"\bwork from home\b", ["WFH"]),
    (r"\bout of office\b", ["OOO"]),
    (r"\bend of day\b", ["EOD"]),
    (r"\bend of week\b", ["EOW"]),
    (r"\bfyi\b", ["FYI"]),
    (r"\blatest\b", ["latest", "ltest"]),
    (r"\bcheck\b", ["chk", "chck"]),
    (r"\bsend\b", ["snd"]),
]

FILLER_PREFIXES = [
    "btw ", "hey ", "hi ", "fyi - ", "quick q - ", "so ", "just checking - ",
    "can u help - ", "", "", "", "",  # empty weighted more
]
FILLER_SUFFIXES = [
    " thanks", " pls", " asap", " ty", " ??", " !!!", " rn", " today", "",
    "", "", "",  # empty weighted more
]

DROP_SUBJECT_PATTERNS = [
    (r"^[Cc]an you\s+", ""),
    (r"^[Cc]ould you\s+", ""),
    (r"^[Pp]lease\s+", ""),
    (r"^[Ii] want to\s+", ""),
    (r"^[Ii] need to\s+", ""),
    (r"^[Ii] would like to\s+", ""),
    (r"^[Ii] need\s+", ""),
    (r"^[Ii] want\s+", ""),
    (r"^[Cc]an [Ii]\s+", ""),
]

GRAMMAR_MUTATIONS = [
    # Drop "my"
    lambda t: re.sub(r"\bmy\b", "", t, count=1).strip(),
    # how many → how much
    lambda t: t.replace("how many", "how much"),
    # is/are swap
    lambda t: t.replace(" is ", " are ") if random.random() < 0.5 else t.replace(" are ", " is "),
    # Missing space (merge two words)
    lambda t: (t[:p] + t[p + 1:]) if (p := random.randint(3, max(4, len(t) - 3))) and t[p] == " " else t,
    # Duplicate a word
    lambda t: (
        lambda ws: " ".join(ws[:i] + [ws[i]] + ws[i:]) if ws else t
    )(t.split()) if (i := random.randint(0, max(0, len(t.split()) - 1))) < len(t.split()) else t,
]


def apply_typo(text: str) -> str:
    words = text.split()
    candidates = [(i, w) for i, w in enumerate(words) if w.lower().rstrip("?,!.") in COMMON_TYPOS]
    if candidates:
        i, w = random.choice(candidates)
        stripped = w.lower().rstrip("?,!.")
        punct = w[len(stripped):]
        words[i] = random.choice(COMMON_TYPOS[stripped]) + punct
        return " ".join(words)
    # fallback: swap two adjacent chars
    if len(text) > 6:
        idx = random.randint(2, len(text) - 3)
        text = text[:idx] + text[idx + 1] + text[idx] + text[idx + 2:]
    return text


def apply_slang(text: str) -> str:
    for pattern, replacements in SLANG_REPLACEMENTS:
        if re.search(pattern, text, flags=re.IGNORECASE) and random.random() < 0.55:
            text = re.sub(pattern, random.choice(replacements), text, count=1, flags=re.IGNORECASE)
    return text


def add_filler(text: str) -> str:
    prefix = random.choice(FILLER_PREFIXES)
    suffix = random.choice(FILLER_SUFFIXES)
    lo = text.lower()
    if lo.startswith(("hi", "hey", "hello")) and prefix.strip() in ("hey", "hi"):
        prefix = ""
    return prefix + text + suffix


def to_lowercase_casual(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[?!.]+$", "", text)
    return text


def drop_subject(text: str) -> str:
    for pattern, repl in DROP_SUBJECT_PATTERNS:
        stripped = re.sub(pattern, repl, text)
        if stripped != text:
            return stripped[:1].upper() + stripped[1:] if stripped else stripped
    return text


def apply_grammar_error(text: str) -> str:
    fn = random.choice(GRAMMAR_MUTATIONS)
    result = fn(text)
    return result if result else text


def add_urgency(text: str) -> str:
    markers = ["URGENT: ", "Urgent - ", "[ASAP] ", "Need help ASAP - ", ""]
    return random.choice(markers) + text


def add_hinglish_suffix(text: str) -> str:
    suffixes = [
        " please batao", " bata do", " help karo", " chahiye mujhe",
        " dikhao", " check karo", " please confirm", " jaldi batao",
        "",
    ]
    return text.rstrip("?.!") + random.choice(suffixes)


# Ordered list of augmentation strategies (will be sampled)
AUGMENTATIONS: list[tuple[str, callable]] = [
    ("clean", lambda t: t),
    ("clean", lambda t: t),                           # weight clean higher
    ("lowercase", to_lowercase_casual),
    ("typo", apply_typo),
    ("slang", apply_slang),
    ("filler", add_filler),
    ("drop_subject", drop_subject),
    ("grammar", apply_grammar_error),
    ("urgency", add_urgency),
    ("hinglish", add_hinglish_suffix),
    ("slang+lower", lambda t: to_lowercase_casual(apply_slang(t))),
    ("typo+filler", lambda t: add_filler(apply_typo(t))),
    ("grammar+lower", lambda t: to_lowercase_casual(apply_grammar_error(t))),
    ("slang+filler", lambda t: add_filler(apply_slang(t))),
    ("typo+lower", lambda t: to_lowercase_casual(apply_typo(t))),
]


def augment(text: str, strategy: str, fn: callable) -> str:
    try:
        result = fn(text)
        return result.strip() if result else text.strip()
    except Exception:
        return text.strip()


# ─────────────────────────────────────────────────────────────────────────────
# Intent template definitions  (25 base templates per intent)
# ─────────────────────────────────────────────────────────────────────────────
INTENT_TEMPLATES: dict[str, dict] = {

    # ═══════════════════════════════ HR ══════════════════════════════════════

    "leave_balance": {
        "domain": "HR",
        "templates": [
            "How many leaves do I have left?",
            "What is my leave balance?",
            "Can you check my remaining {leave_type}?",
            "How many {leave_type} do I have?",
            "What is my current PTO balance?",
            "Show me my leave balance please",
            "I want to know my remaining leave days",
            "Check my leave balance",
            "How many leaves are left for me this year?",
            "What's my vacation balance?",
            "Tell me how many leaves I still have",
            "How many more leaves can I take?",
            "What's left of my annual leave?",
            "I need to check my leave quota",
            "How many paid leaves do I have remaining?",
            "Balance of my {leave_type}?",
            "How many ELs do I have?",
            "How much PTO is left this quarter?",
            "Pending leave count?",
            "Still have any sick leaves?",
            "I want to check my leave status",
            "How many offs do I have left?",
            "What is my leave entitlement balance?",
            "Remaining leaves for the year?",
            "Can you show me how many leaves I've used?",
        ],
    },

    "leave_policy": {
        "domain": "HR",
        "templates": [
            "What is the maternity leave policy?",
            "How many {leave_type} am I entitled to per year?",
            "What are the rules for taking {leave_type}?",
            "Can I carry forward my unused leaves?",
            "What is the leave encashment policy?",
            "How does the sick leave policy work?",
            "Tell me about the paternity leave policy",
            "What's the policy for emergency leave?",
            "Is there a sabbatical leave policy?",
            "How many days notice is needed before applying leave?",
            "What is the leave without pay policy?",
            "Can I take a half-day leave?",
            "What types of leaves are available in the company?",
            "How many CLs do we get per year?",
            "What is the policy for bereavement leave?",
            "What's the company leave structure?",
            "Rules for availing {leave_type}?",
            "Leave policy for new joiners?",
            "Can I take leave during probation?",
            "What are the leave carry-forward rules?",
            "How many leaves do we get annually?",
            "What's the comp-off leave policy?",
            "Is there a flexi leave option?",
            "What is the leave accumulation limit?",
            "How does leave lapsing work at year end?",
        ],
    },

    "leave_application": {
        "domain": "HR",
        "templates": [
            "I want to apply for {leave_type} tomorrow",
            "Please approve my leave request for {leave_count}",
            "How do I apply for leave?",
            "I need to take {leave_count} off starting Monday",
            "Apply casual leave for tomorrow",
            "Submit leave application for next week",
            "I want to take a day off on Friday",
            "Can I take {leave_type} from Monday to Wednesday?",
            "Help me apply for sick leave today",
            "I need to request {leave_count} of emergency leave",
            "Book my leave for {month}",
            "I am not feeling well, I want to apply sick leave",
            "Raise a leave request for me",
            "Mark me on leave from tomorrow please",
            "I have a personal emergency and need leave urgently",
            "Can I get an off tomorrow?",
            "I want 2 days off next week",
            "How to submit leave request on the portal?",
            "Mark my attendance as leave for this Friday",
            "I need to take leave for a doctor visit",
            "I want to take {leave_type} from {month} 10 to {month} 14",
            "Can I apply for a half-day leave tomorrow afternoon?",
            "My child is unwell, I need to take leave",
            "Apply leave for the holiday period",
            "I want to extend my leave by one more day",
        ],
    },

    "holiday_calendar": {
        "domain": "HR",
        "templates": [
            "Is Monday a public holiday?",
            "What are the upcoming holidays this month?",
            "Show me the holiday calendar for {month}",
            "List all holidays this year",
            "Is {month} 15th a holiday?",
            "When is the next long weekend?",
            "How many holidays do we have left this year?",
            "Is Diwali a company holiday?",
            "What's the holiday schedule for the year?",
            "Are there any holidays next week?",
            "What holidays are coming up in {month}?",
            "Is there any holiday on this Friday?",
            "When is the next national holiday?",
            "Any optional holidays I can avail?",
            "Is the office closed on Christmas?",
            "Holiday list for Q3?",
            "Are we working on Republic Day?",
            "Which days are declared as restricted holidays?",
            "How many optional holidays can I take?",
            "Is tomorrow a gazetted holiday?",
            "When is the next 3-day weekend?",
            "Is this Saturday a working day?",
            "Upcoming public holidays list for {month}?",
            "Office closed dates this quarter?",
            "Is {month} 26th a holiday or working day?",
        ],
    },

    "attendance": {
        "domain": "HR",
        "templates": [
            "Show my attendance for {month}",
            "What is my attendance percentage this month?",
            "How many days was I present this week?",
            "Check my attendance record please",
            "Was I marked present on {month} 10th?",
            "My attendance report for last month please",
            "How many days have I been absent this month?",
            "Show attendance summary for {month}",
            "Did I miss any working day this week?",
            "My attendance looks incorrect, can you check?",
            "I need an attendance correction for yesterday",
            "I forgot to punch in today, can you help?",
            "How many working days are there this month?",
            "I was WFH yesterday but it's showing me as absent",
            "Can you fix my attendance for last Friday?",
            "How many times have I been late this month?",
            "My punch-in time recorded is incorrect",
            "Show me my absent days this quarter",
            "I need to download my attendance sheet",
            "How do I raise an attendance regularization request?",
            "Was I present last Monday?",
            "My biometric is not registering, what do I do?",
            "Attendance regularization status?",
            "Show me my monthly attendance trend",
            "How is my attendance compared to last month?",
        ],
    },

    "employee_profile": {
        "domain": "HR",
        "templates": [
            "Show my employee profile",
            "What is my employee ID?",
            "Where can I find my personal details in the system?",
            "How do I update my phone number in the HR portal?",
            "Show my org details",
            "I want to see my employment information",
            "What is my date of joining?",
            "Show my designation and department",
            "How do I change my address in the HR system?",
            "Can I see my joining letter?",
            "What is my cost center?",
            "Who is my HR SPOC?",
            "Show my probation details",
            "When does my probation period end?",
            "What is my current grade or band?",
            "I need an employee certificate",
            "Can I get an employment verification letter?",
            "What is my PF account number?",
            "How to update my emergency contact in the system?",
            "What team am I part of?",
            "I need to update my bank account details",
            "My designation in the system is wrong, how to fix?",
            "Show my complete employment history",
            "Where can I find my offer letter?",
            "What is my reporting structure?",
        ],
    },

    "reporting_manager": {
        "domain": "HR",
        "templates": [
            "Who is my reporting manager?",
            "Who is my immediate supervisor?",
            "Who do I report to?",
            "Tell me my manager's name",
            "Who is my boss?",
            "Is {name} my manager?",
            "Who is the manager of the HR team?",
            "Who has been assigned as my supervisor?",
            "Who should I report to for leave approval?",
            "Has my reporting manager been changed recently?",
            "Who is my skip-level manager?",
            "Who approves my leave requests?",
            "I need my manager's contact information",
            "Who is my L1 manager?",
            "Who is my project manager?",
            "What is my reporting chain?",
            "Who manages me officially in the system?",
            "Who is my line manager?",
            "Who do I escalate issues to?",
            "Who is the head of my department?",
            "My manager details are incorrect in the system",
            "Can you give me my manager's email?",
            "Who is above my manager?",
            "Is {name} still my reporting manager?",
            "Who is the BU head for my team?",
        ],
    },

    "organization_structure": {
        "domain": "HR",
        "templates": [
            "Who reports to {name}?",
            "Show me the org chart",
            "What is the team structure under {name}?",
            "Who are the direct reports of {name}?",
            "How many people are in my team?",
            "What is the department hierarchy?",
            "Show the organization structure",
            "Who are the members of the engineering team?",
            "Who reports to the CTO?",
            "Get me the org chart for finance department",
            "What's the reporting structure for IT?",
            "How big is the HR team?",
            "How many direct reports does {name} have?",
            "Who is {name}'s manager?",
            "Show the company hierarchy chart",
            "Department-wise headcount breakdown?",
            "Who leads the development team?",
            "Is {name} a manager or individual contributor?",
            "What level is {name} in the org?",
            "Who are the VPs in the organization?",
            "What is the organization's reporting structure?",
            "How many teams are under {name}?",
            "Who is the CHRO?",
            "Show me the L1 leaders of the company",
            "What departments fall under the COO?",
        ],
    },

    "onboarding": {
        "domain": "HR",
        "templates": [
            "What documents are needed for joining?",
            "What is the onboarding process?",
            "I'm joining next week, what do I need to bring?",
            "What happens on day one at the company?",
            "What are the joining formalities?",
            "Is there a welcome kit for new employees?",
            "What induction programs are there for freshers?",
            "How long is the onboarding period?",
            "What is the probation duration for new hires?",
            "Who do I contact on my first day?",
            "What is the IT setup process for new employees?",
            "Who is my buddy during onboarding?",
            "I need a joining formalities checklist",
            "What system access do I get on day one?",
            "New employee orientation schedule?",
            "What is the background verification process?",
            "When will my PF and ESI registration happen?",
            "What policies should I read as a new joiner?",
            "I just joined, what should I do first?",
            "New hire checklist please",
            "How do I set up my official email?",
            "When will I get my employee ID?",
            "What is the training plan for new joiners?",
            "Who handles new employee onboarding?",
            "Can I visit office before my joining date?",
        ],
    },

    "offboarding": {
        "domain": "HR",
        "templates": [
            "What is the resignation process?",
            "How do I resign from the company?",
            "What is the notice period?",
            "How do I submit my resignation letter?",
            "What is the exit interview process?",
            "How long is the standard notice period?",
            "What happens to my PF when I leave?",
            "How do I get a relieving letter?",
            "What's the full and final settlement process?",
            "How do I return company assets?",
            "Can my notice period be waived or bought out?",
            "When will I get my experience letter?",
            "What is the last working day process?",
            "When does F&F settlement happen?",
            "How do I transfer my PF on exit?",
            "What is the exit clearance process?",
            "Who do I hand over my laptop to when I leave?",
            "What is the exit policy?",
            "Can I get an NOC letter?",
            "When will I receive my service certificate?",
            "What is the gratuity eligibility and process?",
            "Exit formalities checklist please",
            "How to withdraw PF after resignation?",
            "What are my dues after resignation?",
            "How many days does F&F processing take?",
        ],
    },

    "handbook_query": {
        "domain": "HR",
        "templates": [
            "What is the probation period?",
            "What does the employee handbook say about code of conduct?",
            "Where can I find the employee handbook?",
            "What is the work-from-home policy?",
            "What are standard office hours?",
            "What is the disciplinary action process?",
            "What are the rules for internet usage at work?",
            "What is the office dress code?",
            "What are the company's core values?",
            "Is there a moonlighting policy?",
            "Is flexible work hours allowed?",
            "What is the anti-harassment policy?",
            "What are the company rules for social media usage?",
            "What does the handbook say about receiving gifts?",
            "What is the conflict of interest policy?",
            "Are personal devices allowed for work?",
            "What are the leave rules during probation period?",
            "What is the non-disclosure agreement?",
            "What is the BYOD policy?",
            "What is the overtime policy?",
            "What are the confidentiality rules?",
            "What is the performance improvement plan process?",
            "Is there a referral policy in the company?",
            "Can I work for another company while employed here?",
            "What are the rules for using company assets?",
        ],
    },

    "performance_policy": {
        "domain": "HR",
        "templates": [
            "How does the appraisal process work?",
            "When is the performance review cycle?",
            "What is the rating system used for appraisals?",
            "How are KPIs set for employees?",
            "What happens if I get a poor performance rating?",
            "When do annual increments happen?",
            "Is there a bell curve in the appraisal system?",
            "How is the bonus calculated?",
            "What is the PIP process?",
            "How do I set my goals for this appraisal cycle?",
            "What is the promotion criteria?",
            "How many rating categories are there?",
            "What does the 'exceeds expectation' rating mean?",
            "What is the annual review schedule?",
            "How do I fill my performance self-assessment?",
            "Is there a mid-year performance review?",
            "How does 360-degree feedback work?",
            "What is the OKR setting process?",
            "How much increment can I expect this year?",
            "What is the variable pay policy?",
            "My performance rating seems incorrect, how do I raise it?",
            "What is the calibration process for ratings?",
            "How are ratings linked to promotions?",
            "What is the feedback submission deadline?",
            "How is performance data used for increments?",
        ],
    },

    # ═══════════════════════════════ Finance ═════════════════════════════════

    "salary": {
        "domain": "Finance",
        "templates": [
            "Show my salary",
            "What is my current salary?",
            "What is my CTC?",
            "How much is my in-hand salary?",
            "What is my monthly take-home amount?",
            "Can I see my salary breakup?",
            "What is my gross vs net salary?",
            "Has my salary been revised recently?",
            "When did I last get a salary hike?",
            "I need my salary details",
            "What is my basic pay?",
            "How much hike did I get this cycle?",
            "How much is my HRA component?",
            "What is my PF deduction amount?",
            "Why is my salary less this month?",
            "What are my variable salary components?",
            "Show my total compensation details",
            "What is my annual gross salary?",
            "Is there a salary revision pending for me?",
            "What is the notice period deduction amount?",
            "How is my salary structured?",
            "What allowances do I get?",
            "My salary is incorrect this month",
            "Show the salary comparison before and after hike",
            "What is the LTA component in my salary?",
        ],
    },

    "payslip": {
        "domain": "Finance",
        "templates": [
            "Download my payslip for {month}",
            "Where can I get my salary slip?",
            "I need my payslip for last month",
            "How do I download my pay stub?",
            "Give me my payslip for {month}",
            "Send me my salary slip for {month}",
            "Where is my payslip for Q2?",
            "I need the payslip for a loan application",
            "Give me last 3 months payslips",
            "I need payslip for visa application",
            "How to get payslip from the employee portal?",
            "Can you email me my payslip?",
            "I lost my payslip, can I get a duplicate?",
            "Payslip for April 2026 please",
            "Get me this month's salary slip",
            "Payslip PDF download kaise karein?",
            "My payslip is not visible in the portal",
            "I need last year's payslips for tax filing",
            "Can I get an annual salary statement?",
            "How are deductions shown in the payslip?",
            "My payslip shows wrong deductions",
            "Payslip for all 12 months last year?",
            "I need official payslip on company letterhead",
            "How to access payslips on mobile?",
            "Where do I find archived payslips?",
        ],
    },

    "reimbursement_status": {
        "domain": "Finance",
        "templates": [
            "Has my reimbursement been approved?",
            "What is the status of my expense claim?",
            "When will I get my reimbursement?",
            "My travel claim is pending, any update?",
            "Did finance approve my reimbursement?",
            "How long does reimbursement approval take?",
            "My claim from last month hasn't been settled yet",
            "Show my pending reimbursement amount",
            "When will my expense claim be credited?",
            "Check my reimbursement claim status",
            "My medical reimbursement is stuck in approval",
            "Why is my reimbursement taking so long?",
            "Claim rejected? Why?",
            "What is the expected reimbursement disbursement date?",
            "My travel expense claim status?",
            "Mobile bill reimbursement status?",
            "Any update on my pending claims?",
            "My reimbursement reference number is R123, check status",
            "How do I track my expense claim?",
            "Finance team ne approve kiya kya?",
            "Reimbursement amount credited to account?",
            "When does the reimbursement cycle close?",
            "Is my claim still under review?",
            "Claim escalation needed, too delayed",
            "How many claims are pending for me?",
        ],
    },

    "reimbursement_policy": {
        "domain": "Finance",
        "templates": [
            "What expenses are reimbursable?",
            "What is the travel reimbursement limit?",
            "Can I claim internet bills?",
            "Is mobile bill reimbursement allowed?",
            "What are the rules for submitting expense claims?",
            "How much can I claim for meals during travel?",
            "What documents are needed for reimbursement?",
            "What is the deadline to submit expense claims?",
            "Is cab expense claimable for official work?",
            "What's the hotel per diem limit for domestic travel?",
            "Can I claim work-from-home allowance?",
            "What receipts do I need to submit for claims?",
            "Is a laptop accessory claimable?",
            "What's the limit for domestic travel expense claim?",
            "How do I submit an expense claim on the portal?",
            "Can I claim fuel expenses for official travel?",
            "Are meals during office travel reimbursable?",
            "Which expenses need prior approval before claiming?",
            "Can I claim books for professional development?",
            "What is the maximum claim amount per month?",
            "Client entertainment expenses, are they claimable?",
            "What's the turnaround time for claim processing?",
            "How far back can I submit expense claims?",
            "Is gym membership reimbursable?",
            "Can I claim internet setup cost for WFH?",
        ],
    },

    "insurance_policy": {
        "domain": "Finance",
        "templates": [
            "What does the health insurance cover?",
            "How much is the insurance sum assured?",
            "Are my parents covered under the company insurance?",
            "Is there dental coverage in our insurance?",
            "Does the insurance cover OPD expenses?",
            "What is the list of cashless hospitals?",
            "How do I add my family to the insurance plan?",
            "What is the group health insurance plan details?",
            "Is maternity covered in company insurance?",
            "How do I use insurance for hospitalization?",
            "What is the room rent limit in insurance?",
            "Are pre-existing conditions covered?",
            "What's the annual claim limit?",
            "How do I get my insurance card?",
            "What is the term life insurance benefit?",
            "What is the accidental insurance cover?",
            "What is my insurance policy number?",
            "How to avail cashless treatment?",
            "What hospitals are in the network for cashless claims?",
            "Can I add my spouse to the group insurance?",
            "When is the insurance renewal?",
            "What is the waiting period for insurance benefits?",
            "Does the insurance cover dental and vision?",
            "What mental health coverage is available?",
            "How many family members can be added to insurance?",
        ],
    },

    "claim_status": {
        "domain": "Finance",
        "templates": [
            "What's the status of my insurance claim?",
            "Has my medical claim been settled?",
            "I submitted a claim last week, any update?",
            "When will my insurance claim be reimbursed?",
            "Was my insurance claim approved?",
            "Why is my insurance claim delayed?",
            "How long does insurance claim settlement take?",
            "My hospitalization claim status?",
            "What is the claim rejection reason?",
            "How do I track my insurance claim online?",
            "I submitted a claim but got no response",
            "My claim number is C456, what's the status?",
            "When will the settlement amount be credited?",
            "Has the insurance company processed my claim?",
            "My cashless claim was processed?",
            "My doctor bill claim status?",
            "The claim has been pending for 3 weeks",
            "How do I escalate a delayed claim?",
            "Claim rejected - what are my options?",
            "Can I resubmit a rejected claim?",
            "What documents are missing from my claim?",
            "Is the TPA handling my claim correctly?",
            "Claim was partially settled, why?",
            "How to get the remaining claim amount?",
            "What is the final status of my claim?",
        ],
    },

    "claim_process": {
        "domain": "Finance",
        "templates": [
            "How do I file an insurance claim?",
            "What is the process to submit a medical claim?",
            "How to raise a health insurance claim?",
            "What are the steps to file a hospitalization claim?",
            "What documents are needed for an insurance claim?",
            "How to get reimbursement for medical expenses?",
            "How do I file a claim online?",
            "What is the difference between cashless and reimbursement claim?",
            "Do I need pre-authorization for a planned surgery?",
            "Where do I submit claim documents?",
            "Where can I get the claim form?",
            "Who do I contact to file an insurance claim?",
            "What is the time limit to file a claim after discharge?",
            "How can I avoid claim rejection?",
            "How to file a claim for an accident?",
            "What is a third-party administrator (TPA)?",
            "How do I contact the TPA?",
            "How to track a claim after submission?",
            "Can I file a claim via mobile app?",
            "Step-by-step guide to file a claim?",
            "Who fills the claim form, me or the hospital?",
            "What is the hospital intimation process for planned admission?",
            "How to file a claim for outpatient treatment?",
            "What happens if I don't inform the TPA before admission?",
            "How long does cashless claim approval take?",
        ],
    },

    "tax_documents": {
        "domain": "Finance",
        "templates": [
            "Download Form 16",
            "I need my Form 16 for ITR filing",
            "How do I get my TDS certificate?",
            "Where can I find my tax documents?",
            "When will Form 16 be available?",
            "I need Form 16 Part A and Part B",
            "I need my investment declaration form",
            "What tax-related documents can I download?",
            "What tax proofs do I need to submit?",
            "How to submit tax-saving investment proofs?",
            "What is the tax declaration submission deadline?",
            "Investment proof submission deadline?",
            "How do I declare rent payment for HRA exemption?",
            "Where can I find Form 12BB?",
            "Can I get a tax computation statement?",
            "How is TDS calculated on my salary?",
            "Can I download the TDS certificate from the portal?",
            "What is the Form 16 issue date?",
            "How do I declare my tax-saving investments?",
            "I submitted the wrong investment proof, how to correct it?",
            "I need Form 16 for 2025-26",
            "What is the Section 80C deduction limit?",
            "How to claim HRA tax exemption?",
            "Can I get a yearly tax statement?",
            "How to declare home loan interest for tax benefit?",
        ],
    },

    "payroll_schedule": {
        "domain": "Finance",
        "templates": [
            "When is salary credited?",
            "What is the payroll processing date?",
            "This month's salary date?",
            "Is salary credited on the last working day?",
            "When does payroll run every month?",
            "My salary hasn't been credited yet",
            "Why is salary delayed this month?",
            "What is the expected salary credit date?",
            "What is the payroll cycle in this company?",
            "Is salary credited on the 1st or end of the month?",
            "What is the payroll processing schedule?",
            "Salary disbursal schedule please",
            "What day does salary come this month?",
            "What is the payroll cutoff date?",
            "When will the revised salary be effective from?",
            "Payroll calendar for 2026?",
            "Will salary be credited before the holiday?",
            "I changed my bank account, will salary come to new account?",
            "Last month's salary still hasn't been received",
            "What happens to salary if I join mid-month?",
            "How is pro-rated salary calculated for partial months?",
            "What is the salary release process for contractors?",
            "Is there a salary hold for notice period?",
            "When does variable pay get credited?",
            "What is the disbursement date for quarterly bonuses?",
        ],
    },

    # ═══════════════════════════════ IT ══════════════════════════════════════

    "asset_request": {
        "domain": "IT",
        "templates": [
            "Request a laptop",
            "I need a new {hardware} for my work",
            "How do I request company equipment?",
            "My {hardware} is not working, I need a new one",
            "Request a {hardware} for a new joiner",
            "I need a second monitor for better productivity",
            "Can I get a standing desk?",
            "I need a wireless headset for video calls",
            "Where is the asset request form?",
            "How long does asset delivery take?",
            "I'd like to request a MacBook for development",
            "My {hardware} is physically damaged, need replacement",
            "Asset request for new team member {name}",
            "Request a laptop for WFH setup",
            "I need a USB hub for my workstation",
            "My laptop battery drains too fast, need replacement",
            "How to track the status of my asset request?",
            "How do I return company assets?",
            "I lost my company phone, how to report?",
            "Which laptop models are available to request?",
            "I need a docking station for my laptop",
            "Request an ergonomic chair for health reasons",
            "Requesting a noise-cancelling headset",
            "Can I request a 4K monitor?",
            "Asset request pending since last week, any update?",
        ],
    },

    "software_request": {
        "domain": "IT",
        "templates": [
            "Install {software} on my laptop",
            "I need {software} for my work",
            "How do I request a software installation?",
            "Can IT install {software} on my machine?",
            "Software installation request for {software}",
            "I need a license for {software}",
            "{software} is not able to be installed, need help",
            "Can I get {software} Pro version?",
            "How long does a software installation request take?",
            "Can you request {software} for my entire team?",
            "My {software} license has expired",
            "I need an IDE for Python and Java development",
            "Request Adobe suite for the design team",
            "VPN software needs to be installed",
            "My {software} is showing a license invalid error",
            "I need database management tools for development",
            "{software} update request please",
            "Is {software} approved for use on company machines?",
            "How to whitelist a software for company use?",
            "My software request was rejected, what's the reason?",
            "I need screen recording software for demos",
            "Can I install extensions for VS Code?",
            "I need a REST client like Postman",
            "Request {software} for the entire project team",
            "Which office productivity tools are pre-approved?",
        ],
    },

    "access_request": {
        "domain": "IT",
        "templates": [
            "Request access to {system}",
            "I need {system} access for my project",
            "How do I get access to {system}?",
            "My access to {system} was revoked, I need it back",
            "Grant me read access to {system}",
            "I can't access {system}, please help",
            "New joiner {name} needs {system} access",
            "My {system} access is pending for a week",
            "How long does access provisioning take?",
            "I need admin rights for this tool",
            "Can you provision {system} access for my team?",
            "My {system} access has expired",
            "Access denied error on {system}, please fix",
            "I need VPN access to work remotely",
            "How to get production system access?",
            "Who approves system access requests?",
            "Access permissions need to be updated",
            "I need read and write access on {system}",
            "Why was my {system} access removed without notice?",
            "I need access to a shared network drive",
            "GitHub repository access request",
            "Who should I contact for elevated access?",
            "Where do I submit access request forms?",
            "I need temporary access for a project",
            "Access review - my access seems incomplete",
        ],
    },

    "vpn_help": {
        "domain": "IT",
        "templates": [
            "VPN isn't working",
            "I can't connect to VPN",
            "VPN connection keeps dropping frequently",
            "How do I set up VPN on my laptop?",
            "What are my VPN credentials?",
            "I'm getting an error while connecting to VPN",
            "VPN is very slow, what should I do?",
            "Which VPN software does the company use?",
            "VPN access was denied, please help",
            "I'm traveling internationally and VPN won't connect",
            "Can you send me the VPN configuration file?",
            "How do I install the VPN client?",
            "How do I reset my VPN password?",
            "Is there a VPN app for my phone?",
            "VPN keeps timing out",
            "Why is VPN blocking certain work sites?",
            "How do I troubleshoot a VPN connection issue?",
            "Getting authentication failed on VPN",
            "Can I use VPN on my personal device?",
            "Which VPN server region should I connect to?",
            "VPN slows down my internet when connected",
            "VPN disconnects every few minutes",
            "How to reconnect to VPN automatically?",
            "VPN is not working after a Windows update",
            "I need remote access to the office server",
        ],
    },

    "password_reset": {
        "domain": "IT",
        "templates": [
            "Reset my password",
            "I forgot my password",
            "How do I change my Windows login password?",
            "I'm locked out of my account, help please",
            "My password has expired, how do I reset it?",
            "How do I reset my Office 365 password?",
            "How to use the self-service password reset?",
            "I need to reset my official email password",
            "I'm getting an incorrect password error",
            "How often do I need to change my password?",
            "My password reset OTP isn't arriving",
            "Forgot my employee portal login credentials",
            "How do I set a strong password?",
            "I need to reset my SAP login password",
            "What is the office WiFi password?",
            "Can I reset my password outside office hours?",
            "I think someone else changed my password",
            "How do I set up multi-factor authentication?",
            "My 2FA is not working after a password reset",
            "How many days before I get a password expiry warning?",
            "Password reset link expired, need a new one",
            "How to sync password across all systems?",
            "I reset my password but still can't log in",
            "Password complexity requirements?",
            "How to reset password from outside the office network?",
        ],
    },

    "account_unlock": {
        "domain": "IT",
        "templates": [
            "Unlock my account",
            "My account got locked",
            "I can't log in because my account is locked",
            "How do I unlock my Active Directory account?",
            "My Windows account has been disabled",
            "Too many wrong password attempts locked my account",
            "I'm getting an account locked out error",
            "How long does it take for the account to auto-unlock?",
            "My email account is locked",
            "My Outlook is not opening due to an account issue",
            "My account was disabled by IT, why?",
            "How do I avoid getting locked out repeatedly?",
            "URGENT: account is locked, I have a meeting now",
            "Can you unlock my account remotely?",
            "Account unlock request, please treat as urgent",
            "My SAP account is locked",
            "My account got locked due to inactivity",
            "How do I unlock my account without IT help?",
            "Account locked after a password reset attempt",
            "Who is the contact for emergency account unlock?",
            "I need my account unlocked immediately",
            "Account has been locked since this morning",
            "I have a presentation and my account is locked",
            "How many failed attempts cause an account lock?",
            "Can accounts be unlocked on weekends?",
        ],
    },

    "hardware_issue": {
        "domain": "IT",
        "templates": [
            "My laptop won't boot",
            "My laptop is very slow, please help",
            "My monitor has a flickering screen",
            "My keyboard is not working",
            "My laptop battery is draining too fast",
            "My printer is not printing",
            "My desktop computer is not starting",
            "My laptop is overheating",
            "My headphones are not being detected",
            "My hard drive is making a strange clicking noise",
            "My laptop screen has gone black",
            "My mouse scroll wheel is not working",
            "My HDMI port is not working on my laptop",
            "My laptop is not charging",
            "I'm getting a blue screen of death (BSOD)",
            "My external hard drive is not recognized",
            "The laptop hinge is broken",
            "My webcam is not working in meetings",
            "There is no sound coming from my laptop",
            "My laptop has been very slow since this morning",
            "My USB ports are not working",
            "My charger is broken, I need a replacement",
            "My touchpad has stopped responding",
            "My system crashes frequently throughout the day",
            "I need a hardware diagnostic check for my laptop",
        ],
    },

    "software_issue": {
        "domain": "IT",
        "templates": [
            "Outlook keeps crashing",
            "{software} is not opening",
            "I'm getting an error message in {software}",
            "Teams audio is not working in calls",
            "My Excel file is not saving",
            "{software} is extremely slow today",
            "I can't open PDF files",
            "Zoom video is not working during meetings",
            "Chrome is not loading websites",
            "{software} is showing a license error",
            "My email is not syncing with the server",
            "I can't join Teams meetings, keeps failing",
            "Outlook is not sending emails",
            "{software} crashes repeatedly throughout the day",
            "My Word document got corrupted",
            "VPN software is not connecting",
            "System updates are stuck and not completing",
            "My browser keeps freezing",
            "Jira is not loading in my browser",
            "{software} stopped working after an update",
            "Software installation is failing with an error",
            "System cannot install pending updates",
            "{software} login is not working",
            "I'm getting an application runtime error",
            "Can you troubleshoot {software} for me?",
        ],
    },

    "security_policy": {
        "domain": "IT",
        "templates": [
            "What is the password policy?",
            "How often should I change my password?",
            "What is the data security policy?",
            "Can I use personal devices for official work?",
            "What is the acceptable use policy for company systems?",
            "What company data can I store on cloud drives?",
            "Is it allowed to use public WiFi for official work?",
            "What should I do if I receive a phishing email?",
            "How do I report a cybersecurity incident?",
            "What is the clean desk policy?",
            "Can I share company data on WhatsApp?",
            "What is the BYOD policy?",
            "What are the password complexity requirements?",
            "Is two-factor authentication mandatory?",
            "How do I identify a phishing email?",
            "What are the data loss prevention rules?",
            "Are USB drives allowed on company laptops?",
            "What is SOC 2 compliance?",
            "When is the next security awareness training?",
            "Can I install browser extensions on my work laptop?",
            "Is it safe to use my personal email on an office laptop?",
            "What is the screen lock policy?",
            "How should I handle sensitive company data?",
            "I want to report a cybersecurity incident",
            "What is the policy for handling customer data?",
        ],
    },

    # ═══════════════════════════════ PMO ═════════════════════════════════════

    "project_assignment": {
        "domain": "PMO",
        "templates": [
            "Which project am I assigned to?",
            "What project am I currently working on?",
            "Show me my current project details",
            "I'm not sure about my project assignment",
            "Has my project been changed recently?",
            "Have I been assigned to a new project?",
            "What are my current project responsibilities?",
            "How many projects am I assigned to?",
            "I need to know my project allocation details",
            "What is my project code?",
            "Has my project changed this month?",
            "I was told I'm on bench, is that correct?",
            "Am I currently on Project Alpha?",
            "What engagement am I mapped to?",
            "Which account am I working under?",
            "What's my current project status?",
            "Show me all projects I'm assigned to",
            "Am I on any active project right now?",
            "Have I been assigned to a new project yet?",
            "Who is my project manager?",
            "I think I've been double-booked on two projects",
            "Was I released from my last project?",
            "What is my current billing status?",
            "Show my project history",
            "When does my current project end?",
        ],
    },

    "project_details": {
        "domain": "PMO",
        "templates": [
            "Tell me about {project}",
            "What is {project} about?",
            "I need details about {project}",
            "Who is the client for {project}?",
            "What is the timeline for {project}?",
            "What is the current status of {project}?",
            "How many people are working on {project}?",
            "What technology stack does {project} use?",
            "What is the budget for {project}?",
            "Who is the project sponsor for {project}?",
            "Is {project} on schedule?",
            "What are the milestones for {project}?",
            "What is the delivery date for {project}?",
            "Can I see a project health report for {project}?",
            "Who are the stakeholders for {project}?",
            "What is the scope of {project}?",
            "What are the known risks for {project}?",
            "Is {project} a fixed price or T&M engagement?",
            "What are the deliverables for {project}?",
            "Where is the project documentation for {project}?",
            "What is my role in {project}?",
            "What is the onshore-offshore split for {project}?",
            "Who is the project coordinator for {project}?",
            "What phase is {project} currently in?",
            "What tools does {project} use for project management?",
        ],
    },

    "resource_allocation": {
        "domain": "PMO",
        "templates": [
            "Am I allocated full time to my current project?",
            "What is my allocation percentage?",
            "Am I 100% billable right now?",
            "I'm on bench, when will I get a project allocation?",
            "How long am I allocated to this project?",
            "Can my allocation be reduced to 50%?",
            "My allocation hasn't been updated in the system",
            "Am I split across multiple projects?",
            "What is my current billability status?",
            "How long have I been on bench?",
            "Can I be allocated to another project?",
            "How do I check my allocation in the system?",
            "What is my billing start date?",
            "I need a project, I've been on bench too long",
            "Am I shadow or billable on this project?",
            "What is shadow resource allocation?",
            "How do I generate a billability report?",
            "When does my current project allocation end?",
            "I need to raise an allocation extension request",
            "My allocation shows the wrong percentage in the system",
            "What is my utilization for this month?",
            "Am I over-allocated across projects?",
            "Can I have a partial allocation to a new project?",
            "What is the expected allocation for next quarter?",
            "Allocation mismatch between portal and manager's plan",
        ],
    },

    "timesheet_status": {
        "domain": "PMO",
        "templates": [
            "Has my timesheet been approved?",
            "What is my timesheet approval status?",
            "My timesheet is still pending approval",
            "Who needs to approve my timesheet?",
            "I submitted my timesheet but it hasn't been approved",
            "My timesheet was rejected, can you tell me why?",
            "How long does timesheet approval usually take?",
            "Can my manager please approve my timesheet today?",
            "Was last week's timesheet approved?",
            "Who is holding up my timesheet approval?",
            "My timesheet approval deadline has passed, help?",
            "How do I check timesheet approval status in the portal?",
            "Is my timesheet visible to my manager?",
            "I got a notification that my timesheet was rejected",
            "Why is my timesheet showing under review?",
            "Can you escalate my timesheet approval?",
            "My timesheet hasn't been approved for 3 days",
            "Can the manager approve timesheets from mobile?",
            "How do I fix and resubmit a rejected timesheet?",
            "My timesheet is locked, how do I unlock it?",
            "Timesheet approval pending from last Monday",
            "Is there a reminder sent to managers for approval?",
            "What happens if my timesheet isn't approved on time?",
            "Timesheet approval SLA?",
            "Who is the backup approver if my manager is on leave?",
        ],
    },

    "timesheet_submission": {
        "domain": "PMO",
        "templates": [
            "Submit this week's timesheet",
            "How do I fill my timesheet?",
            "I forgot to fill my timesheet yesterday",
            "Where do I enter my timesheet hours?",
            "I need to fill timesheet for last week",
            "Where is the timesheet portal link?",
            "How do I add WFH hours in the timesheet?",
            "Can I submit a timesheet for a past week?",
            "What are the different timesheet entry categories?",
            "I entered wrong hours in my timesheet",
            "How do I raise a timesheet correction request?",
            "How do I add a project code in the timesheet?",
            "When is the timesheet submission deadline?",
            "How do I add overtime hours in the timesheet?",
            "Can I submit a timesheet late?",
            "Where do I log training hours in the timesheet?",
            "How do I enter bench time in the timesheet?",
            "Submit timesheet for the client project please",
            "Last month's timesheet is still pending",
            "Can I get access to the timesheet portal?",
            "I forgot to submit my timesheet, what happens now?",
            "Can I submit timesheet before Friday?",
            "How many hours per day should I log?",
            "Which project code should I use for my timesheet?",
            "How to add a leave day in the timesheet?",
        ],
    },

    "project_policy": {
        "domain": "PMO",
        "templates": [
            "What is the bench allocation policy?",
            "How long can I stay on bench before action is taken?",
            "What is the travel policy for onsite deputation?",
            "What are the overtime rules for project work?",
            "Can I work on multiple projects simultaneously?",
            "What is the background check requirement for new projects?",
            "What is the project exit policy?",
            "Can I refuse a project assignment?",
            "What is the transfer policy between projects?",
            "How is bench time handled during appraisal?",
            "What are the onsite deputation rules?",
            "Can I negotiate project assignment terms?",
            "What is the policy for traveling to a client location?",
            "When is a project extension granted?",
            "What is the policy for project release or roll-off?",
            "What is the learning time policy while on bench?",
            "How are bench resources typically utilized?",
            "What is the project staffing policy?",
            "Can I request a specific project or technology?",
            "What are the client NDA requirements for a new project?",
            "What is the IP policy for project work?",
            "What is the shadow resource policy?",
            "Internal vs external project allocation rules?",
            "Is overtime compensated on project assignments?",
            "What is the billability target for associates?",
        ],
    },

    # ═══════════════════════════════ Administration ═══════════════════════════

    "travel_policy": {
        "domain": "Administration",
        "templates": [
            "What is the travel reimbursement policy?",
            "How much can I claim for domestic travel?",
            "What is the per diem for business travel?",
            "Do I need pre-approval for travel?",
            "What class am I allowed to fly for business travel?",
            "How do I book official travel?",
            "Is there a preferred travel agency?",
            "What hotels are approved for official travel?",
            "Can I claim personal vehicle use for official travel?",
            "What is the travel advance process?",
            "What is the international travel policy?",
            "Can I upgrade my flight class on company expenses?",
            "Is taxi or car rental more appropriate for official travel?",
            "How do I submit a travel expense report?",
            "What is the mileage reimbursement rate?",
            "Can I travel business class for long-haul flights?",
            "Does the company provide a travel kit?",
            "What is the daily allowance during official travel?",
            "Can I book last-minute travel and claim it?",
            "Travel policy for team offsites and outstation meetings?",
            "What are the rules for conference travel?",
            "How far in advance should travel be booked?",
            "Can I combine personal travel with official travel?",
            "What is the travel allowance for onsite deputation?",
            "Is travel insurance covered by the company?",
        ],
    },

    "office_facility": {
        "domain": "Administration",
        "templates": [
            "Book a meeting room for tomorrow",
            "How do I reserve a conference room?",
            "Is room 301 available at 3pm?",
            "I need to book the large conference room for Monday",
            "How many people can fit in meeting room B?",
            "Can you share the meeting room booking system link?",
            "I need to cancel my room booking for today",
            "I need a room for a client presentation",
            "All meeting rooms seem to be booked, any alternatives?",
            "Where is the cafeteria in this office?",
            "Where is the first aid kit on this floor?",
            "How do I book the auditorium for a town hall?",
            "Facility management contact number?",
            "The AC is not working in my bay",
            "I need a quiet room for confidential calls",
            "Book a room for 10 people tomorrow at 2pm",
            "Does meeting room 5 have a whiteboard?",
            "I need a room with video conferencing setup",
            "I want to cancel a room booking",
            "Does room 205 have a projector?",
            "Where is the nearest restroom on the 4th floor?",
            "I have an infrastructure complaint to register",
            "Housekeeping complaint - my workstation area is not clean",
            "How do I book a hot desk for tomorrow?",
            "Is the terrace area available for small team meetings?",
        ],
    },

    "parking": {
        "domain": "Administration",
        "templates": [
            "How do I apply for a parking slot?",
            "How do I get a parking sticker?",
            "Is parking available at this office?",
            "I need a parking slot for my car",
            "How do I register for the parking facility?",
            "How many parking slots are available currently?",
            "I'm on the parking waitlist, any update?",
            "Can I park my bike inside the office premises?",
            "Where is the two-wheeler parking area?",
            "My parking pass has expired, how do I renew it?",
            "Can I transfer my parking slot to a colleague?",
            "Is there any alternative parking near the office?",
            "Where is visitor parking?",
            "I want to request a permanent parking slot",
            "When is the next parking lottery?",
            "What is the process to get a car parking permit?",
            "I lost my parking sticker, what do I do?",
            "Can I use visitor parking temporarily while waiting for a slot?",
            "Is EV charging available in the parking lot?",
            "What is the status of my parking slot allotment?",
            "How do I report a parking rule violation?",
            "My reserved parking slot was occupied by someone else today",
            "How many parking slots are available per floor?",
            "My parking pass is expiring soon, send renewal reminder",
            "What documents do I need to register my vehicle for parking?",
        ],
    },

    "visitor_pass": {
        "domain": "Administration",
        "templates": [
            "Request a visitor pass for my guest",
            "How do I get a visitor pass made?",
            "My client is visiting tomorrow, I need a visitor pass",
            "What is the guest entry process?",
            "How do I register a visitor in advance?",
            "I need to register a visitor for today",
            "My visitor is at reception, please issue a pass",
            "How long is a visitor pass valid for?",
            "Can my parent visit me at the office?",
            "I urgently need a visitor pass for today",
            "How many visitors can I register at one time?",
            "Can visitors access the cafeteria?",
            "Which floors can visitors access?",
            "My visitor needs all-day access",
            "How do I cancel a visitor registration?",
            "How do I get an entry pass for a vendor?",
            "My vendor is at the entrance, please give access",
            "Can I get a multi-day visitor pass?",
            "Does the visitor need to carry a photo ID?",
            "My guest is waiting at reception",
            "I need a visitor pass for an interview candidate",
            "How do I arrange access for an external consultant?",
            "Request a temporary access badge for a contractor",
            "What information do I need to provide to register a visitor?",
            "What are the office visiting hours for guests?",
        ],
    },

    "office_timings": {
        "domain": "Administration",
        "templates": [
            "What are the official office timings?",
            "What time does the office open?",
            "What are the standard work hours?",
            "When does the office close?",
            "What are the core working hours?",
            "Is there a flexi-timing option?",
            "Is the office open from 9 to 6?",
            "Can I work from 10am to 7pm?",
            "What is the standard shift timing?",
            "What are the night shift timings?",
            "Is Saturday a working day?",
            "What are the US shift hours?",
            "What time do UK timezone employees work?",
            "What is the grace period for late arrival?",
            "Are there any changes to office timings during holidays?",
            "Do we have summer working hours?",
            "How many hours per week is the standard work week?",
            "Can I work a 4-day week?",
            "What are the early morning shift timings?",
            "What time is the lunch break?",
            "Do we have a half day on Fridays?",
            "What time does the office officially close?",
            "Can I start at 7am to leave early in the evening?",
            "What are the company's standard working hours per day?",
            "Are we eligible for night shift differential pay?",
        ],
    },

    "cafeteria": {
        "domain": "Administration",
        "templates": [
            "What is today's cafeteria menu?",
            "Is there a vegetarian option available today?",
            "What's on the lunch menu today?",
            "What time does the cafeteria close?",
            "Does the office canteen serve breakfast?",
            "What's the cafeteria special today?",
            "Is there a pantry on my floor?",
            "Does the cafeteria accept digital payments?",
            "Which floor has the coffee machine?",
            "What are the cafeteria operating hours?",
            "Can you share this week's cafeteria menu?",
            "What are today's lunch specials?",
            "Is vegan food available in the cafeteria?",
            "How do I check my cafeteria wallet balance?",
            "How do I top up my cafeteria card?",
            "Is there a subsidized meal plan for employees?",
            "What's on the menu for Friday?",
            "What time does the canteen stop serving?",
            "What breakfast items are available in the morning?",
            "Is tea and coffee available all day?",
            "What are the snack bar timings?",
            "I have a complaint about cafeteria food quality",
            "Is outside food allowed to be eaten in the cafeteria?",
            "Does the cafeteria have a salad bar?",
            "What is the monthly meal subscription plan?",
        ],
    },

    # ═══════════════════════════════ General ═════════════════════════════════

    "greeting": {
        "domain": "General",
        "templates": [
            "{greeting_word}",
            "{greeting_word}!",
            "{greeting_word}, how are you?",
            "{greeting_word}, I need some help",
            "{greeting_word} there",
            "{greeting_word} buddy",
            "{greeting_word}, good morning",
            "{greeting_word}, good afternoon",
            "Hiii",
            "Heyyy!",
            "Hello there!",
            "Hey assistant!",
            "Good morning!",
            "Good afternoon!",
            "Good evening!",
            "Morning!",
            "Namaste!",
            "Hy",
            "Helloo",
            "Sup",
            "Hey yo",
            "Hiyaa",
            "Hey, are you there?",
            "Hi! Just checking if you're online",
            "Hello, hope you're doing well!",
        ],
    },

    "thanks": {
        "domain": "General",
        "templates": [
            "Thank you!",
            "Thanks",
            "Thanks a lot",
            "Thank you so much",
            "Thx!",
            "Thnx",
            "ty",
            "Thanks, that was really helpful",
            "Thanks buddy",
            "I appreciate your help",
            "Thanks for the information",
            "You're awesome, thanks!",
            "Perfect, thank you",
            "Got it, thanks",
            "Thanks for clarifying that",
            "Much appreciated",
            "Thanks, will check now",
            "Got what I needed, thanks!",
            "OK thanks, bye",
            "Noted, ty!",
            "Cheers",
            "Thanks mate",
            "That's great, thanks!",
            "Thanks for the quick response",
            "Exactly what I needed, thank you!",
        ],
    },

    "help": {
        "domain": "General",
        "templates": [
            "What can you do?",
            "Help me",
            "What are your capabilities?",
            "How can you help me?",
            "Show me what you can assist with",
            "I need help with something",
            "What topics can I ask you about?",
            "Give me a list of things you handle",
            "What kind of questions can you answer?",
            "I don't know where to start",
            "What domains do you cover?",
            "Can you handle IT queries?",
            "Do you handle finance questions?",
            "How do I use this assistant?",
            "Guide me on what I can ask",
            "Available commands or topics?",
            "What features do you have?",
            "Can I ask HR questions here?",
            "I have a query, can you help?",
            "Do you support payroll questions?",
            "Can you check my leave balance?",
            "What is this bot for?",
            "Options available please",
            "I'm new here, what can you do?",
            "Help me navigate this assistant",
        ],
    },

    "clarification": {
        "domain": "General",
        "templates": [
            "What do you mean?",
            "I didn't understand that response",
            "Can you explain that again?",
            "Could you repeat that please?",
            "What are you trying to say?",
            "Please clarify",
            "That response is confusing",
            "I'm not following you",
            "Can you rephrase that?",
            "Can you be more specific?",
            "I'm confused by your answer",
            "That's too technical, can you simplify?",
            "Can you give me an example?",
            "I don't get it",
            "Huh?",
            "What do you mean exactly?",
            "Can you explain in simpler terms?",
            "I need more details on that",
            "That answer isn't clear to me",
            "Can you elaborate please?",
            "Sorry I didn't catch that, say again?",
            "Your response is not clear, please try again",
            "Can you break that down for me?",
            "What does that mean in practical terms?",
            "I need a clearer explanation",
        ],
    },

    "fallback": {
        "domain": "General",
        "templates": [
            "I don't understand",
            "That doesn't make sense",
            "Not sure what you mean",
            "This is confusing",
            "I'm completely lost",
            "This doesn't help me at all",
            "That's the wrong answer",
            "That's not what I asked",
            "You're not understanding my question",
            "Can we start over please?",
            "Forget it",
            "Never mind",
            "This assistant is not helpful",
            "Can I speak to a human agent?",
            "Transfer me to HR please",
            "Connect me to support",
            "I want to talk to a real person",
            "Not helpful at all",
            "Please try again",
            "You gave me the wrong information",
            "Can I escalate this issue?",
            "Is there a human I can contact?",
            "This bot doesn't understand me",
            "I give up, please connect me to someone",
            "I need to speak with an actual HR person",
        ],
    },

    "chitchat": {
        "domain": "General",
        "templates": [
            "How are you?",
            "What's up?",
            "How's it going?",
            "Are you a bot or a real person?",
            "What's your name?",
            "Do you ever sleep?",
            "Are you smart?",
            "Tell me a joke",
            "Do you know any good jokes?",
            "You seem very helpful!",
            "Are you always this fast?",
            "What are you built with?",
            "Who created you?",
            "You're pretty cool!",
            "Do you understand Hindi?",
            "Can you speak in Telugu?",
            "Are you like ChatGPT?",
            "How's your day going?",
            "What's the weather like today?",
            "I'm bored, can we chat?",
            "Do you have feelings?",
            "Good job, bot!",
            "You made a mistake just now",
            "Can you recommend a good restaurant nearby?",
            "What's your favourite colour?",
        ],
    },
}


# ─────────────────────────────────────────────────────────────────────────────
# Generation engine
# ─────────────────────────────────────────────────────────────────────────────

def generate_for_intent(intent: str, meta: dict, target: int = EXAMPLES_PER_INTENT) -> list[dict]:
    domain = meta["domain"]
    base_templates = meta["templates"]
    seen: set[str] = set()
    examples: list[dict] = []

    # Round 1: fill slots × every augmentation strategy
    for template in base_templates:
        for _name, fn in AUGMENTATIONS:
            filled = fill_slots(template)
            text = augment(filled, _name, fn).strip()
            if text and text.lower() not in seen:
                seen.add(text.lower())
                examples.append({"text": text, "intent": intent, "domain": domain})

    # Round 2: additional random augmentation passes until we have enough
    attempts = 0
    while len(examples) < target and attempts < target * 20:
        attempts += 1
        template = random.choice(base_templates)
        filled = fill_slots(template)
        # Randomly chain 1-3 augmentations
        chain_len = random.randint(1, 3)
        selected = random.sample(AUGMENTATIONS, min(chain_len, len(AUGMENTATIONS)))
        text = filled
        for _name, fn in selected:
            text = augment(text, _name, fn)
        text = text.strip()
        if text and text.lower() not in seen:
            seen.add(text.lower())
            examples.append({"text": text, "intent": intent, "domain": domain})

    random.shuffle(examples)
    return examples[:target]


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    all_examples: list[dict] = []
    intent_counts: dict[str, int] = {}

    print(f"Generating {EXAMPLES_PER_INTENT} examples per intent for {len(INTENT_TEMPLATES)} intents …\n")

    for intent, meta in INTENT_TEMPLATES.items():
        examples = generate_for_intent(intent, meta, EXAMPLES_PER_INTENT)
        intent_counts[intent] = len(examples)
        all_examples.extend(examples)
        print(f"  {meta['domain']:20s}  {intent:30s}  {len(examples):4d} examples")

    random.shuffle(all_examples)

    split_idx = int(len(all_examples) * TRAIN_RATIO)
    train_examples = all_examples[:split_idx]
    eval_examples = all_examples[split_idx:]

    train_path = OUTPUT_DIR / "intents_train.jsonl"
    eval_path = OUTPUT_DIR / "intents_eval.jsonl"

    with open(train_path, "w", encoding="utf-8") as f:
        for ex in train_examples:
            f.write(json.dumps(ex, ensure_ascii=False) + "\n")

    with open(eval_path, "w", encoding="utf-8") as f:
        for ex in eval_examples:
            f.write(json.dumps(ex, ensure_ascii=False) + "\n")

    print(f"\n{'-' * 60}")
    print(f"Total examples   : {len(all_examples):,}")
    print(f"Train split (80%): {len(train_examples):,}  ->  {train_path}")
    print(f"Eval  split (20%): {len(eval_examples):,}  ->  {eval_path}")
    print(f"Intents          : {len(INTENT_TEMPLATES)}")
    print(f"Domains          : {len(set(v['domain'] for v in INTENT_TEMPLATES.values()))}")

    # Verify minimum count
    under_target = {k: v for k, v in intent_counts.items() if v < EXAMPLES_PER_INTENT}
    if under_target:
        print(f"\nWARNING - these intents are below {EXAMPLES_PER_INTENT} examples:")
        for intent, count in under_target.items():
            print(f"  {intent}: {count}")
    else:
        print(f"\nAll {len(INTENT_TEMPLATES)} intents reached {EXAMPLES_PER_INTENT} examples. OK")


if __name__ == "__main__":
    main()
