"""Privacy policy content: what Birhan collects, why, who can see it and your rights.

This is the single source of truth used by the Trust Center, consent records and
API responses. It is deliberately written in plain language and makes no promise
that information is immune from lawful disclosure or that Birhan determines tax.

Design position (not legal advice): aligned with the Ethiopian Personal Data
Protection Proclamation (PDPP) principles — lawful basis, purpose limitation,
data minimisation, accuracy, storage limitation, security and data-subject
rights — and financial-sector record-keeping expectations. Qualified Ethiopian
legal counsel should review this before production use.
"""

from __future__ import annotations

from typing import Any

from app.core.config import settings

STATEMENT_VERSION = settings.consent_statement_version

# Each category states plainly why it is collected and whether the SME can decline it.
DATA_CATEGORIES: list[dict[str, Any]] = [
    {
        "key": "business_profile",
        "label": "Business identity & contacts",
        "examples": "Business name, sector, region, city, woreda, phone number, description, established year, employees.",
        "why": "Identifies your business, matches you to suitable financing opportunities and supports eligibility checks.",
        "required": True,
        "used_in_credit_model": True,
        "retention": "Retained while your account is active and for the retention period you consent to (default 84 months), unless a longer period is required by law.",
        "shared_with": "Only institutions you explicitly share with; DBE credit officers for assessment.",
    },
    {
        "key": "financial_records",
        "label": "Monthly business financials",
        "examples": "Monthly revenue, operating expenses, loan repayments, cash balance and digital inflows.",
        "why": "Used to analyse cash flow and repayment capacity for an explainable credit assessment. You can enter these yourself — no bank statement is required.",
        "required": True,
        "used_in_credit_model": True,
        "retention": "Retained with your account for the consent retention period.",
        "shared_with": "Only institutions you explicitly share with; DBE credit officers for assessment.",
    },
    {
        "key": "business_licence",
        "label": "Business licence / registration documents",
        "examples": "Business licence, commercial registration certificate, TIN certificate.",
        "why": "Helps confirm your business legally exists and strengthens your verification status. Some financing products require it; basic assessment does not.",
        "required": False,
        "used_in_credit_model": False,
        "retention": "Retained with your account for the consent retention period.",
        "shared_with": "Assigned credit officers; institutions you explicitly share with.",
    },
    {
        "key": "bank_statements",
        "label": "Bank statements / transaction records",
        "examples": "Statements or transaction summaries from a bank account in your business's name.",
        "why": "Optional evidence that can strengthen confidence in your declared cash flow. Declining this does not block a credit assessment.",
        "required": False,
        "used_in_credit_model": False,
        "retention": "Retained with your account for the consent retention period.",
        "shared_with": "Assigned credit officers; institutions you explicitly share with.",
    },
    {
        "key": "mobile_money_records",
        "label": "Mobile-money transaction records",
        "examples": "Merchant wallet statements or summaries.",
        "why": "Optional evidence of digital sales for businesses without long bank histories. Declining does not block an assessment.",
        "required": False,
        "used_in_credit_model": False,
        "retention": "Retained with your account for the consent retention period.",
        "shared_with": "Assigned credit officers; institutions you explicitly share with.",
    },
    {
        "key": "sales_receipts_invoices",
        "label": "Sales receipts and invoices",
        "examples": "Customer receipts, sales invoices, cash-sale summaries.",
        "why": "Optional evidence that supports your reported revenue. Uploading a receipt does not by itself make a record 'verified'.",
        "required": False,
        "used_in_credit_model": False,
        "retention": "Retained with your account for the consent retention period.",
        "shared_with": "Assigned credit officers; institutions you explicitly share with.",
    },
    {
        "key": "expense_records",
        "label": "Expense records",
        "examples": "Supplier receipts, purchase invoices, rent and payroll records.",
        "why": "Optional evidence that supports your reported operating expenses.",
        "required": False,
        "used_in_credit_model": False,
        "retention": "Retained with your account for the consent retention period.",
        "shared_with": "Assigned credit officers; institutions you explicitly share with.",
    },
    {
        "key": "tax_documents",
        "label": "Tax documents (only if you choose to provide them)",
        "examples": "TIN certificate, tax declaration or payment receipts you voluntarily upload.",
        "why": "Optional. If you choose to upload a tax document, it is used only as supporting evidence of business activity. Birhan does not determine your tax liability, does not file anything with tax authorities, and you do not need to provide tax documents to use Birhan.",
        "required": False,
        "used_in_credit_model": False,
        "retention": "Retained with your account for the consent retention period, or deleted earlier on request where no legal duty to keep it applies.",
        "shared_with": "Assigned credit officers; institutions you explicitly share with. Never shared with tax authorities by Birhan.",
    },
    {
        "key": "ownership_inclusion",
        "label": "Ownership & inclusion information",
        "examples": "Women-owned / youth-owned indicators, owner age and gender.",
        "why": "Optional. Used only to monitor inclusion and to match targeted financing windows. Gender and age are never used as credit-scoring features.",
        "required": False,
        "used_in_credit_model": False,
        "retention": "Retained with your account for the consent retention period.",
        "shared_with": "Aggregate inclusion reporting only; not shared with financing partners as individual data.",
    },
    {
        "key": "identity_fayda",
        "label": "Identity (Fayda) details",
        "examples": "Fayda number or linkage status.",
        "why": "Optional identity check. No live Fayda connection is configured in this prototype; format checks only.",
        "required": False,
        "used_in_credit_model": False,
        "retention": "Retained with your account for the consent retention period.",
        "shared_with": "Assigned credit officers; institutions you explicitly share with.",
    },
    {
        "key": "project_reports_evidence",
        "label": "Project progress reports & evidence",
        "examples": "Milestone reports, delivery photos, receipts, field inspection notes.",
        "why": "Used after financing is approved to monitor the funded project, verify progress and produce early-warning alerts.",
        "required": True,
        "used_in_credit_model": False,
        "retention": "Retained with your account for the consent retention period, or as required for audit/record-keeping duties.",
        "shared_with": "Assigned monitoring and credit officers; the financing institution that funded the project.",
    },
]

CATEGORY_KEYS = [c["key"] for c in DATA_CATEGORIES]
CATEGORY_LABELS = {c["key"]: c["label"] for c in DATA_CATEGORIES}

# Consent purposes. "required_core" consents are necessary for the service to work;
# optional purposes can be granted or withdrawn at any time.
PURPOSES: list[dict[str, Any]] = [
    {
        "key": "credit_assessment",
        "label": "Credit assessment & eligibility matching",
        "description": "Produce an explainable credit assessment and match your business with suitable financing opportunities.",
        "is_core": True,
        "withdrawable": False,
        "requires_institution": False,
        "categories": ["business_profile", "financial_records"],
        "availability": "available",
    },
    {
        "key": "project_monitoring",
        "label": "Project monitoring (after financing)",
        "description": "Track milestones, evidence and early-warning indicators for any project you finance through Birhan.",
        "is_core": True,
        "withdrawable": False,
        "requires_institution": False,
        "categories": ["project_reports_evidence"],
        "availability": "available",
    },
    {
        "key": "share_with_institution",
        "label": "Share my information with a specific financing institution",
        "description": "Share the categories you select with the exact institution you choose, for a stated financing purpose.",
        "is_core": False,
        "withdrawable": True,
        "requires_institution": True,
        "categories": CATEGORY_KEYS,
        "availability": "available",
    },
    {
        "key": "bank_statement_import",
        "label": "Bank statement import (authorized integration)",
        "description": "Allow a bank to send statement summaries directly. No live bank integration is connected — consent is recorded but no data is imported.",
        "is_core": False,
        "withdrawable": True,
        "requires_institution": True,
        "categories": ["bank_statements"],
        "availability": "integration_not_live",
    },
    {
        "key": "mobile_money_import",
        "label": "Mobile-money statement import (authorized integration)",
        "description": "Allow a mobile-money provider to send wallet summaries directly. No live integration is connected.",
        "is_core": False,
        "withdrawable": True,
        "requires_institution": True,
        "categories": ["mobile_money_records"],
        "availability": "integration_not_live",
    },
    {
        "key": "identity_verification",
        "label": "Fayda identity check",
        "description": "Allow an identity check against Fayda. No live Fayda connection is connected in this prototype; only local format checks run.",
        "is_core": False,
        "withdrawable": True,
        "requires_institution": False,
        "categories": ["identity_fayda"],
        "availability": "integration_not_live",
    },
    {
        "key": "tax_document_use",
        "label": "Use of tax documents (optional)",
        "description": "Allows tax documents you voluntarily upload to be used as supporting verification evidence. Birhan never files with tax authorities or determines tax liability.",
        "is_core": False,
        "withdrawable": True,
        "requires_institution": False,
        "categories": ["tax_documents"],
        "availability": "available",
    },
]
PURPOSE_MAP = {p["key"]: p for p in PURPOSES}

NOTICES = {
    "tax": (
        "Birhan does not determine, calculate or advise on your tax liability, and using Birhan does not "
        "guarantee any tax outcome. Birhan does not file information with tax authorities. No tax document "
        "is required to use Birhan; if you choose to upload one it is used only as supporting evidence of "
        "business activity and may be withdrawn from use at any time."
    ),
    "lawful_disclosure": (
        "We do not promise that information is immune from lawful disclosure. Information may be disclosed "
        "where required by Ethiopian law, a valid court order, a lawful regulatory or law-enforcement request, "
        "or where necessary to establish or defend a legal claim. Where legally permitted we will record and "
        "notify you of such a request, but we cannot guarantee advance notice."
    ),
    "purpose_limitation": (
        "Your information is used only for the purposes you consent to. It is never sold, and never shared "
        "with unrelated organisations or for undisclosed purposes. Sharing with a financing institution "
        "requires a specific consent naming that institution and the categories you chose."
    ),
    "encryption": (
        "Sensitive identifiers (TIN, licence number, Fayda number, phone) are encrypted at rest, and uploaded "
        "documents are encrypted before being written to storage. Data in transit must be protected with "
        "HTTPS/TLS in production. Access is restricted by role and, for financing partners, by institution "
        "membership plus your explicit sharing consent."
    ),
    "compliance": (
        "Birhan is designed to align with the Ethiopia Personal Data Protection Proclamation and financial-sector "
        "record-keeping expectations (purpose limitation, minimisation, retention limits, data-subject rights, "
        "audit logging). This is a design position, not legal advice; qualified Ethiopian legal counsel should "
        "review before production, and production hosting of personal data should be in Ethiopia or an approved "
        "jurisdiction."
    ),
}

SUBJECT_RIGHTS = [
    "Access: review the information Birhan holds about your business and who has accessed it.",
    "Correction: update your profile and records directly, or request human review of an inaccurate figure.",
    "Withdraw optional consent: revoke sharing with any institution or any optional purpose at any time.",
    "Explanation: see the factors behind every automated credit assessment.",
    "Erasure: request deletion after the retention period, subject to legal record-keeping duties.",
    "Restriction: request that we pause use of disputed information while it is reviewed.",
]


def catalog() -> dict[str, Any]:
    return {
        "statement_version": STATEMENT_VERSION,
        "categories": DATA_CATEGORIES,
        "purposes": PURPOSES,
        "notices": NOTICES,
        "subject_rights": SUBJECT_RIGHTS,
        "default_retention_months": 84,
        "compliance_note": NOTICES["compliance"],
        "framework": (
            "Ethiopia Personal Data Protection Proclamation (PDPP) principles: lawful basis, purpose limitation, "
            "data minimisation, accuracy, storage limitation, security and data-subject rights. Subject to "
            "qualified legal review."
        ),
    }
