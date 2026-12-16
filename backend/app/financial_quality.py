"""Financial data provenance and quality checks.

Clearly separates what the platform knows:

- verified     : recorded from a bank statement, mobile-money export or officer assessment
- unverified   : self-declared by the business, no independent source yet
- estimated    : self-declared figures that look like rounded estimates rather than books
- missing      : months inside the review window with no record at all

Never presents unverified data as verified.
"""

from __future__ import annotations

from datetime import date
from typing import Any

VERIFIED_SOURCES = ("bank_statement", "mobile_money", "assessor")
SOURCE_LABELS = {
    "declared": "Business declaration (unverified)",
    "bank_statement": "Bank statement (verified source)",
    "mobile_money": "Mobile-money statement (verified source)",
    "assessor": "Officer assessment (officer-recorded)",
}


def _month_index(period: str) -> int:
    y, m = period.split("-")
    return int(y) * 12 + int(m)


def _label(idx: int) -> str:
    y, m = divmod(idx - 1, 12)
    return f"{y:04d}-{m + 1:02d}"


def _is_round(v: float) -> bool:
    return v >= 50_000 and v % 50_000 == 0


def assess_data_quality(sme) -> dict[str, Any]:
    records = sorted(sme.financials, key=lambda r: (r.period, r.source))
    if not records:
        return {
            "sme_id": sme.id,
            "months_available": 0,
            "window": None,
            "provenance": [],
            "summary": {"verified": 0, "unverified": 0, "estimated": 0, "missing": 0},
            "sources_breakdown": {},
            "checks": [{"code": "no_records", "severity": "high", "message": "No financial records have been submitted yet."}],
            "missing_months": [],
            "score": 0,
            "sufficient_for_assessment": False,
            "explanation": "At least 3 months of monthly revenue and operating-expense records are needed before a credit assessment can be produced. Unverified declarations are accepted; bank or mobile-money statements are optional and only raise confidence.",
        }

    by_period: dict[str, list] = {}
    for r in records:
        by_period.setdefault(r.period, []).append(r)

    latest_idx = _month_index(max(by_period))
    window_len = 12
    start_idx = latest_idx - window_len + 1
    now = date.today()
    current_idx = now.year * 12 + now.month

    provenance: list[dict[str, Any]] = []
    missing_months: list[str] = []
    counts = {"verified": 0, "unverified": 0, "estimated": 0, "missing": 0}
    checks: list[dict[str, str]] = []
    sources_seen: dict[str, int] = {}

    for idx in range(start_idx, latest_idx + 1):
        period = _label(idx)
        recs = by_period.get(period, [])
        if not recs:
            missing_months.append(period)
            counts["missing"] += 1
            provenance.append({"period": period, "status": "missing", "sources": [], "revenue": None})
            continue
        for r in recs:
            sources_seen[r.source] = sources_seen.get(r.source, 0) + 1
        verified_recs = [r for r in recs if r.source in ("bank_statement", "mobile_money")]
        officer_recs = [r for r in recs if r.source == "assessor"]
        declared_recs = [r for r in recs if r.source == "declared"]
        primary = verified_recs[0] if verified_recs else (officer_recs[0] if officer_recs else declared_recs[0])
        if verified_recs:
            status = "verified"
        elif officer_recs:
            status = "verified"
        else:
            looks_estimated = _is_round(primary.revenue) and _is_round(primary.operating_expenses)
            status = "estimated" if looks_estimated else "unverified"
        counts[status] += 1
        provenance.append(
            {
                "period": period,
                "status": status,
                "sources": sorted({r.source for r in recs}),
                "revenue": round(primary.revenue, 2),
                "operating_expenses": round(primary.operating_expenses, 2),
            }
        )
        # Conflicting records across sources for the same month
        if len(recs) > 1:
            revs = [r.revenue for r in recs]
            if max(revs) > 0 and (max(revs) - min(revs)) / max(revs) > 0.2:
                checks.append(
                    {
                        "code": "conflicting_sources",
                        "severity": "medium",
                        "message": f"{period}: recorded revenue differs by more than 20% between sources ({', '.join(sorted({r.source for r in recs}))}). The higher-confidence source is used; review the other.",
                    }
                )

    # Month-to-month swings on the primary series
    series = [p for p in provenance if p.get("revenue") is not None]
    for prev, cur in zip(series, series[1:]):
        pr, cr = prev["revenue"] or 0.0, cur["revenue"] or 0.0
        if pr > 0:
            change = (cr - pr) / pr
            if change > 1.2:
                checks.append({"code": "revenue_spike", "severity": "medium", "message": f"{cur['period']}: revenue is {change * 100:.0f}% higher than the previous month — confirm it is not a one-off or data-entry error."})
            elif change < -0.6:
                checks.append({"code": "revenue_drop", "severity": "medium", "message": f"{cur['period']}: revenue fell {abs(change) * 100:.0f}% from the previous month — check whether this is seasonal or a trend."})
    for r in records:
        if r.revenue > 0 and r.digital_inflow > r.revenue * 1.05 + 1:
            checks.append({"code": "inflow_exceeds_revenue", "severity": "high", "message": f"{r.period}: digital inflow (ETB {r.digital_inflow:,.0f}) exceeds declared revenue (ETB {r.revenue:,.0f})."})
            break
    for r in records:
        if r.revenue > 0 and r.operating_expenses > r.revenue * 1.2:
            checks.append({"code": "expenses_exceed_revenue", "severity": "medium", "message": f"{r.period}: operating expenses exceed revenue — verify the figures and explain the loss."})
            break
    if len(records) >= 3:
        round_decl = sum(1 for r in records if r.source == "declared" and _is_round(r.revenue) and _is_round(r.operating_expenses))
        if round_decl >= max(3, int(0.8 * len([r for r in records if r.source == "declared"]))):
            checks.append({"code": "round_figures", "severity": "low", "message": "Most declared months use round multiples of ETB 50,000, which usually indicates estimates rather than bookkeeping records."})
    if missing_months:
        checks.append({"code": "record_gaps", "severity": "medium", "message": f"{len(missing_months)} month(s) in the last 12 have no record: {', '.join(missing_months[:6])}{'…' if len(missing_months) > 6 else ''}."})
    if latest_idx < current_idx - 1:
        checks.append({"code": "stale_records", "severity": "low", "message": f"The latest record is {_label(latest_idx)}, which is more than one month old. Recent months improve assessment confidence."})

    verified_count = counts["verified"]
    quality_score = int(min(100, len(by_period) * 6 + verified_count * 12 + (10 if len(by_period) >= 6 else 0)))
    sufficient = len(by_period) >= 3
    order = {"high": 0, "medium": 1, "low": 2}
    checks.sort(key=lambda c: order.get(c["severity"], 9))

    explanation = (
        f"{len(by_period)} month(s) of records are available inside the 12-month review window. "
        f"{verified_count} month(s) come from a verified source, {counts['unverified']} are unverified declarations and "
        f"{counts['estimated']} look like rounded estimates. "
        + ("There is enough data for an indicative assessment." if sufficient else "At least 3 months are needed for an assessment; confidence will remain low until more months are added.")
    )

    return {
        "sme_id": sme.id,
        "months_available": len(by_period),
        "window": {"start": _label(start_idx), "end": _label(latest_idx)},
        "provenance": provenance,
        "summary": counts,
        "sources_breakdown": {k: {"count": v, "label": SOURCE_LABELS.get(k, k), "verified": k in VERIFIED_SOURCES} for k, v in sorted(sources_seen.items())},
        "checks": checks,
        "missing_months": missing_months,
        "score": quality_score,
        "sufficient_for_assessment": sufficient,
        "explanation": explanation,
        "note": "Verified means recorded from a bank/mobile-money statement or an officer assessment; it is not an audit. Unverified declarations are never displayed as verified.",
    }
