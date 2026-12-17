"""Evidence-based business verification engine.

Four clearly separated statuses:

- verified           : independently confirmed through a real authorized source
                       (e.g. a bank confirmation reference). Never assigned just
                       because a document was uploaded.
- document_supported : supporting documents were received and reviewed by an
                       officer, but the information has NOT been independently
                       confirmed by the source.
- self_reported      : entered/uploaded by the SME without sufficient reviewed
                       supporting evidence.
- needs_review       : a discrepancy, duplicate or missing item needs a human
                       to look at it.

No live bank, mobile-money, tax-authority or government integration is connected
in this prototype. Records recorded from statements are therefore shown as
document-supported, with the missing live confirmation stated explicitly.

Checks are screening signals for human review. They are never an accusation of
fraud and never an automatic rejection.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

STATUS_VERIFIED = "verified"
STATUS_DOCUMENT_SUPPORTED = "document_supported"
STATUS_SELF_REPORTED = "self_reported"
STATUS_NEEDS_REVIEW = "needs_review"
MISSING = "missing"

STATUSES = [STATUS_VERIFIED, STATUS_DOCUMENT_SUPPORTED, STATUS_SELF_REPORTED, STATUS_NEEDS_REVIEW]

STATUS_META: dict[str, dict[str, str]] = {
    STATUS_VERIFIED: {
        "label": "Verified",
        "short": "Verified",
        "description": "Independently confirmed through a reliable authorized source (e.g. a bank or mobile-money provider confirmation reference).",
    },
    STATUS_DOCUMENT_SUPPORTED: {
        "label": "Document-supported",
        "short": "Document-supported",
        "description": "Supporting documents were received and reviewed, but the figures are not independently confirmed by the source.",
    },
    STATUS_SELF_REPORTED: {
        "label": "Self-reported",
        "short": "Self-reported",
        "description": "Entered or uploaded by the business without reviewed supporting evidence.",
    },
    STATUS_NEEDS_REVIEW: {
        "label": "Needs review",
        "short": "Needs review",
        "description": "A discrepancy, duplicate or missing item requires a human to review it.",
    },
}

DOC_CATEGORIES: list[dict[str, Any]] = [
    {
        "key": "bank_statement",
        "label": "Bank statement / transaction record",
        "description": "Statement or transaction summary for a business bank account.",
        "foundation_for": "financial_records",
        "authorized_source_possible": True,
    },
    {
        "key": "mobile_money_statement",
        "label": "Mobile-money statement",
        "description": "Merchant wallet statement or transaction summary.",
        "foundation_for": "financial_records",
        "authorized_source_possible": True,
    },
    {
        "key": "sales_receipt",
        "label": "Sales receipt",
        "description": "Customer receipt or cash-sale record supporting revenue.",
        "foundation_for": "financial_records",
        "authorized_source_possible": False,
    },
    {
        "key": "invoice",
        "label": "Sales or purchase invoice",
        "description": "Invoice supporting revenue or an expense.",
        "foundation_for": "financial_records",
        "authorized_source_possible": False,
    },
    {
        "key": "expense_record",
        "label": "Expense record",
        "description": "Supplier receipt, rent, payroll or purchase record.",
        "foundation_for": "financial_records",
        "authorized_source_possible": False,
    },
    {
        "key": "business_licence",
        "label": "Business licence",
        "description": "Valid business licence issued by the competent authority.",
        "foundation_for": "business_profile",
        "authorized_source_possible": True,
    },
    {
        "key": "registration_document",
        "label": "Registration / TIN document",
        "description": "Commercial registration or TIN certificate.",
        "foundation_for": "business_profile",
        "authorized_source_possible": True,
    },
    {
        "key": "tax_document",
        "label": "Tax document (optional)",
        "description": "Voluntary supporting tax document. Birhan never files with tax authorities; providing this is optional.",
        "foundation_for": "business_profile",
        "authorized_source_possible": True,
    },
    {
        "key": "project_report",
        "label": "Project report / evidence",
        "description": "Progress report, delivery photo, receipt or inspection record for a funded project.",
        "foundation_for": "project_reports_evidence",
        "authorized_source_possible": False,
    },
    {
        "key": "other",
        "label": "Other supporting document",
        "description": "Any other document that supports your business information.",
        "foundation_for": "business_profile",
        "authorized_source_possible": False,
    },
]
DOC_CATEGORY_MAP = {c["key"]: c for c in DOC_CATEGORIES}
DOC_CATEGORY_LABELS = {c["key"]: c["label"] for c in DOC_CATEGORIES}

STATEMENT_DOCS = {"bank_statement", "mobile_money_statement"}
TRANSACTION_DOCS = {"sales_receipt", "invoice", "expense_record"}

INTEGRATION_NOTE = (
    "No live bank, mobile-money, credit-bureau, tax-authority or government integration is connected in this "
    "prototype. Records received from statements are shown as document-supported, not independently verified, "
    "until a real authorized source confirms them."
)
DISCLAIMER = (
    "Inconsistency flags are screening signals for a human to review. They are not proof of fraud, and limited "
    "formal records never automatically disqualify a business."
)


def _month_index(period: str) -> int:
    y, m = period.split("-")
    return int(y) * 12 + int(m)


def _label(idx: int) -> str:
    y, m = divmod(idx - 1, 12)
    return f"{y:04d}-{m + 1:02d}"


def _is_round(v: float) -> bool:
    return v >= 50_000 and v % 50_000 == 0


def _today() -> date:
    return date.today()


def _ensure_aware(dt: datetime | None) -> datetime | None:
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def evaluate_document_on_upload(doc, sibling_docs: list) -> tuple[str, list[dict[str, Any]]]:
    """Initial checks when a document is uploaded. Never returns 'verified'.

    A freshly uploaded document is at best self-reported (awaiting review);
    duplicates, future dates or a date/period mismatch put it in needs_review.
    """
    checks: list[dict[str, Any]] = []
    status = STATUS_SELF_REPORTED
    for other in sibling_docs:
        if other.sha256 == doc.sha256:
            checks.append(
                {
                    "code": "duplicate_document",
                    "severity": "high",
                    "message": f"This file is identical to document #{other.id} ({other.original_name}) already on file. "
                    "Confirm whether it was uploaded twice or supports a different period.",
                }
            )
            status = STATUS_NEEDS_REVIEW
            break
    if doc.doc_date is not None:
        if doc.doc_date > _today():
            checks.append({"code": "future_document_date", "severity": "medium", "message": "The document date is in the future — confirm it was entered correctly."})
            status = STATUS_NEEDS_REVIEW
        if doc.period and doc.doc_date.strftime("%Y-%m") != doc.period:
            checks.append(
                {
                    "code": "date_period_mismatch",
                    "severity": "medium",
                    "message": f"The document is dated {doc.doc_date.isoformat()} but was linked to period {doc.period}. Confirm the period it supports.",
                }
            )
            status = STATUS_NEEDS_REVIEW
    if doc.stated_amount is not None and doc.stated_amount < 0:
        checks.append({"code": "negative_amount", "severity": "high", "message": "The stated amount is negative."})
        status = STATUS_NEEDS_REVIEW
    return status, checks


def _primary_record(records: list):
    if not records:
        return None
    for src in ("bank_statement", "mobile_money", "assessor", "declared"):
        for r in records:
            if r.source == src:
                return r
    return records[0]


def compute_verification(sme) -> dict[str, Any]:
    """Full verification assessment for a business (records + documents + checks)."""
    records = sorted(list(sme.financials), key=lambda r: (r.period, r.source))
    documents = sorted(list(getattr(sme, "documents", []) or []), key=lambda d: d.created_at)
    doc_checks: dict[int, list[dict[str, Any]]] = {d.id: [] for d in documents}
    checks: list[dict[str, Any]] = []

    by_period: dict[str, list] = {}
    for r in records:
        by_period.setdefault(r.period, []).append(r)

    # ---------------- Financial consistency checks ----------------
    latest_idx = _month_index(max(by_period)) if by_period else None
    missing_months: list[str] = []
    if latest_idx is not None:
        start_idx = latest_idx - 11
        for idx in range(start_idx, latest_idx + 1):
            period = _label(idx)
            if period not in by_period:
                missing_months.append(period)
        if missing_months:
            checks.append(
                {
                    "code": "record_gaps",
                    "severity": "medium",
                    "category": "missing_document",
                    "message": f"{len(missing_months)} month(s) in the last 12 have no record: {', '.join(missing_months[:6])}{'…' if len(missing_months) > 6 else ''}. Missing months are optional; they lower confidence.",
                }
            )
        current_idx = _today().year * 12 + _today().month
        if latest_idx < current_idx - 1:
            checks.append(
                {
                    "code": "stale_records",
                    "severity": "low",
                    "category": "consistency",
                    "message": f"The latest record is {_label(latest_idx)}, more than one month old. More recent records improve confidence.",
                }
            )

    period_flags: dict[str, list[str]] = {}
    for period, recs in by_period.items():
        if len(recs) > 1:
            revs = [r.revenue for r in recs]
            if max(revs) > 0 and (max(revs) - min(revs)) / max(revs) > 0.2:
                checks.append(
                    {
                        "code": "conflicting_sources",
                        "severity": "medium",
                        "category": "discrepancy",
                        "period": period,
                        "message": f"{period}: recorded revenue differs by more than 20% between sources ({', '.join(sorted({r.source for r in recs}))}). A human should confirm which figure is right.",
                    }
                )
                period_flags.setdefault(period, []).append("conflicting_sources")

    # Month-to-month comparison of revenue and expense ratio
    series = []
    for period in sorted(by_period):
        primary = _primary_record(by_period[period])
        series.append((period, primary))
    for (prev_p, prev), (cur_p, cur) in zip(series, series[1:]):
        pr, cr = (prev.revenue if prev else 0.0) or 0.0, (cur.revenue if cur else 0.0) or 0.0
        if pr > 0:
            change = (cr - pr) / pr
            if change > 1.2:
                checks.append({"code": "revenue_spike", "severity": "medium", "category": "consistency", "period": cur_p, "message": f"{cur_p}: revenue is {change * 100:.0f}% higher than the previous month — confirm it is not a one-off or data-entry error."})
            elif change < -0.6:
                checks.append({"code": "revenue_drop", "severity": "medium", "category": "consistency", "period": cur_p, "message": f"{cur_p}: revenue fell {abs(change) * 100:.0f}% from the previous month — check whether this is seasonal or a trend."})
        if prev and cur and pr > 0 and cr > 0:
            prev_ratio = (prev.operating_expenses or 0) / pr
            cur_ratio = (cur.operating_expenses or 0) / cr
            if abs(cur_ratio - prev_ratio) > 0.25:
                direction = "increased" if cur_ratio > prev_ratio else "fell"
                checks.append(
                    {
                        "code": "expense_ratio_swing",
                        "severity": "low",
                        "category": "consistency",
                        "period": cur_p,
                        "message": f"{cur_p}: the operating-expense share of revenue {direction} from {prev_ratio * 100:.0f}% to {cur_ratio * 100:.0f}% — ask whether costs are explained by the month's activity.",
                    }
                )
    for r in records:
        if r.revenue > 0 and r.digital_inflow > r.revenue * 1.05 + 1:
            checks.append({"code": "inflow_exceeds_revenue", "severity": "high", "category": "discrepancy", "period": r.period, "message": f"{r.period}: digital inflow (ETB {r.digital_inflow:,.0f}) exceeds declared revenue (ETB {r.revenue:,.0f}). Confirm the figures."})
            period_flags.setdefault(r.period, []).append("inflow_exceeds_revenue")
            break
    for r in records:
        if r.revenue > 0 and r.operating_expenses > r.revenue * 1.2:
            checks.append({"code": "expenses_exceed_revenue", "severity": "medium", "category": "consistency", "period": r.period, "message": f"{r.period}: operating expenses exceed revenue — verify the figures and the explanation for the loss."})
            break
    declared = [r for r in records if r.source == "declared"]
    if len(records) >= 3 and declared:
        round_decl = sum(1 for r in declared if _is_round(r.revenue) and _is_round(r.operating_expenses))
        if round_decl >= max(3, int(0.8 * len(declared))):
            checks.append({"code": "round_figures", "severity": "low", "category": "consistency", "message": "Most declared months use round multiples of ETB 50,000, which often indicates estimates rather than bookkeeping records."})

    # ---------------- Document checks ----------------
    docs_by_period: dict[str, list] = {}
    for d in documents:
        if d.period:
            docs_by_period.setdefault(d.period, []).append(d)
    seen_sha: dict[str, Any] = {}
    for d in documents:
        own = doc_checks[d.id]
        # stored checks from upload
        for c in d.checks or []:
            if isinstance(c, dict):
                own.append(c)
        # duplicate by hash (against earlier documents)
        if d.sha256 in seen_sha:
            msg = f"Duplicate document: identical to document #{seen_sha[d.sha256].id} ({seen_sha[d.sha256].original_name})."
            if not any(c.get("code") == "duplicate_document" for c in own):
                own.append({"code": "duplicate_document", "severity": "high", "message": msg})
        else:
            seen_sha[d.sha256] = d
        if d.period and d.doc_date and d.doc_date.strftime("%Y-%m") != d.period:
            if not any(c.get("code") == "date_period_mismatch" for c in own):
                own.append({"code": "date_period_mismatch", "severity": "medium", "message": f"Document dated {d.doc_date.isoformat()} does not fall in linked period {d.period}."})
        # amount consistency against the reported monthly record
        rec = _primary_record(by_period.get(d.period or "", []))
        if rec is not None and d.stated_amount is not None and rec.revenue > 0:
            if d.doc_category in STATEMENT_DOCS:
                diff = abs(d.stated_amount - rec.revenue) / rec.revenue
                if diff > 0.2:
                    own.append(
                        {
                            "code": "statement_amount_mismatch",
                            "severity": "high",
                            "message": f"Document #{d.id} ({d.doc_category}) states ETB {d.stated_amount:,.0f} for {d.period}, but declared revenue is ETB {rec.revenue:,.0f} ({diff * 100:.0f}% difference).",
                        }
                    )
                    period_flags.setdefault(d.period, []).append("statement_amount_mismatch")
            elif d.doc_category in TRANSACTION_DOCS:
                if d.stated_amount > rec.revenue * 1.25:
                    own.append(
                        {
                            "code": "document_amount_exceeds_revenue",
                            "severity": "medium",
                            "message": f"Document #{d.id} states ETB {d.stated_amount:,.0f}, more than the declared revenue of ETB {rec.revenue:,.0f} for {d.period}. Confirm whether it is a one-off or an expense.",
                        }
                    )
                    period_flags.setdefault(d.period, []).append("document_amount_exceeds_revenue")
        if d.verification_status == STATUS_NEEDS_REVIEW and not own:
            own.append({"code": "awaiting_review", "severity": "medium", "message": "Flagged for human review."})
        # Reviewed documents with 'document_supported' / 'verified' carry no automatic new flag.
        for c in own:
            checks.append({**c, "document_id": d.id, "category": c.get("category", "discrepancy")})

    # ---------------- Missing-document detection (informational, optional) ----------------
    for period in sorted(by_period):
        if not docs_by_period.get(period):
            checks.append(
                {
                    "code": "no_supporting_document",
                    "severity": "low",
                    "category": "missing_document",
                    "period": period,
                    "message": f"{period}: no supporting document on file. This is optional — declarations are accepted — but a receipt or statement raises confidence.",
                }
            )
    if getattr(sme, "has_license", False) and not any(d.doc_category in ("business_licence",) for d in documents):
        checks.append({"code": "licence_not_uploaded", "severity": "low", "category": "missing_document", "message": "A licence is marked as held but no licence document has been uploaded. Optional unless a product requires it."})

    # ---------------- Record statuses ----------------
    record_rows: list[dict[str, Any]] = []
    counts = {s: 0 for s in STATUSES}
    for r in records:
        period_docs = docs_by_period.get(r.period, [])
        flag = bool(period_flags.get(r.period))
        officer_note = r.verification_note
        if r.verification_status in STATUSES:
            if r.verification_status != STATUS_VERIFIED or (r.authorized_source and r.authorized_ref and r.verified_at):
                status = r.verification_status
            else:
                status = STATUS_NEEDS_REVIEW
        elif flag:
            status = STATUS_NEEDS_REVIEW
        else:
            verified_doc = next((d for d in period_docs if d.verification_status == STATUS_VERIFIED and d.authorized_source and d.verified_at), None)
            supported_doc = next((d for d in period_docs if d.verification_status == STATUS_DOCUMENT_SUPPORTED), None)
            if verified_doc is not None:
                status = STATUS_VERIFIED
            elif supported_doc is not None:
                status = STATUS_DOCUMENT_SUPPORTED
            elif r.source in ("bank_statement", "mobile_money", "assessor"):
                # Recorded from a statement/assessment — reviewed support, but no live source confirmation.
                status = STATUS_DOCUMENT_SUPPORTED
            else:
                status = STATUS_SELF_REPORTED
        counts[status] += 1
        record_rows.append(
            {
                "record_id": r.id,
                "period": r.period,
                "source": r.source,
                "revenue": round(r.revenue, 2),
                "operating_expenses": round(r.operating_expenses, 2),
                "digital_inflow": round(r.digital_inflow, 2),
                "verification_status": status,
                "status_label": STATUS_META[status]["label"],
                "status_description": STATUS_META[status]["description"],
                "independent_confirmation": status == STATUS_VERIFIED,
                "authorized_source": r.authorized_source,
                "authorized_ref": r.authorized_ref,
                "verified_at": r.verified_at.isoformat() if r.verified_at else None,
                "verified_by": r.verified_by,
                "officer_decided": r.verification_status is not None,
                "officer_note": officer_note,
                "linked_documents": [
                    {"id": d.id, "doc_category": d.doc_category, "original_name": d.original_name, "verification_status": d.verification_status, "verified_at": d.verified_at.isoformat() if d.verified_at else None}
                    for d in period_docs
                ],
            }
        )
    record_rows.sort(key=lambda x: (x["period"], x["source"]), reverse=True)

    document_rows: list[dict[str, Any]] = []
    for d in documents:
        own = doc_checks.get(d.id, [])
        document_rows.append(
            {
                "id": d.id,
                "doc_category": d.doc_category,
                "category_label": DOC_CATEGORY_LABELS.get(d.doc_category, d.doc_category),
                "original_name": d.original_name,
                "mime": d.mime,
                "size": d.size,
                "period": d.period,
                "stated_amount": d.stated_amount,
                "doc_date": d.doc_date.isoformat() if d.doc_date else None,
                "issuer_name": d.issuer_name,
                "source_type": d.source_type,
                "verification_status": d.verification_status,
                "status_label": STATUS_META.get(d.verification_status, {}).get("label", d.verification_status),
                "status_description": STATUS_META.get(d.verification_status, {}).get("description", ""),
                "independent_confirmation": d.verification_status == STATUS_VERIFIED and bool(d.authorized_source),
                "authorized_source": d.authorized_source,
                "authorized_ref": d.authorized_ref,
                "verified_by": d.verified_by,
                "verified_at": d.verified_at.isoformat() if d.verified_at else None,
                "verification_note": d.verification_note,
                "uploaded_by": d.uploaded_by,
                "uploaded_at": d.created_at.isoformat() if d.created_at else None,
                "checks": own,
                "related_foundation": DOC_CATEGORY_MAP.get(d.doc_category, {}).get("foundation_for"),
                "request_id": d.request_id,
                "notes": d.notes,
            }
        )
    document_rows.sort(key=lambda x: x["id"], reverse=True)

    open_requests = [
        {"id": r.id, "category": r.category, "period": r.period, "message": r.message, "status": r.status, "created_at": r.created_at.isoformat() if r.created_at else None}
        for r in sorted(list(getattr(sme, "document_requests", []) or []), key=lambda x: x.created_at, reverse=True)
        if r.status == "open"
    ]

    order = {"high": 0, "medium": 1, "low": 2}
    checks.sort(key=lambda c: order.get(c.get("severity", "low"), 9))

    total_records = len(records)
    summary = {
        "verified": counts[STATUS_VERIFIED],
        "document_supported": counts[STATUS_DOCUMENT_SUPPORTED],
        "self_reported": counts[STATUS_SELF_REPORTED],
        "needs_review": counts[STATUS_NEEDS_REVIEW],
        "missing_months": len(missing_months),
        "records_total": total_records,
        "documents_total": len(documents),
        "documents_awaiting_review": sum(1 for d in documents if d.verification_status == STATUS_SELF_REPORTED),
        "open_document_requests": len(open_requests),
    }

    explanation = (
        f"{total_records} monthly record(s) on file: {counts[STATUS_VERIFIED]} verified through an authorized source, "
        f"{counts[STATUS_DOCUMENT_SUPPORTED]} document-supported, {counts[STATUS_SELF_REPORTED]} self-reported and "
        f"{counts[STATUS_NEEDS_REVIEW]} needing human review. {len(documents)} document(s) uploaded."
    )

    return {
        "sme_id": sme.id,
        "business_name": sme.business_name,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "window": {"end": _label(latest_idx) if latest_idx else None},
        "statuses": summary,
        "status_meta": STATUS_META,
        "doc_categories": DOC_CATEGORIES,
        "records": record_rows,
        "documents": document_rows,
        "checks": checks,
        "open_requests": open_requests,
        "missing_months": missing_months,
        "explanation": explanation,
        "integration_note": INTEGRATION_NOTE,
        "disclaimer": DISCLAIMER,
    }
