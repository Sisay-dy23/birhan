"""Inference-time ML helpers: credit scoring, project delay risk, expense anomaly, matching.

All models load from backend/artifacts. If artifacts are missing, training runs once.
"""

from __future__ import annotations

import json
import math
from datetime import date, datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from app.ml.train import (
    ARTIFACT_DIR,
    CREDIT_FEATURES,
    DELAY_FEATURES,
    FEATURE_LABELS,
    REGION_ACCESS_RISK,
    SECTOR_RISK,
    train_all,
)

FORMALIZATION_SCORE = {"formal": 1.0, "semi_formal": 0.55, "informal": 0.2}


def _ensure_artifacts() -> None:
    needed = ["credit_model.joblib", "delay_model.joblib", "anomaly_model.joblib", "credit_metrics.json", "delay_metrics.json"]
    if not all((ARTIFACT_DIR / n).exists() for n in needed):
        train_all()


@lru_cache(maxsize=1)
def credit_bundle() -> dict[str, Any]:
    _ensure_artifacts()
    bundle = joblib.load(ARTIFACT_DIR / "credit_model.joblib")
    bundle["metrics"] = json.loads((ARTIFACT_DIR / "credit_metrics.json").read_text(encoding="utf-8"))
    return bundle


@lru_cache(maxsize=1)
def delay_bundle() -> dict[str, Any]:
    _ensure_artifacts()
    bundle = joblib.load(ARTIFACT_DIR / "delay_model.joblib")
    bundle["metrics"] = json.loads((ARTIFACT_DIR / "delay_metrics.json").read_text(encoding="utf-8"))
    return bundle


@lru_cache(maxsize=1)
def anomaly_bundle() -> dict[str, Any]:
    _ensure_artifacts()
    return joblib.load(ARTIFACT_DIR / "anomaly_model.joblib")


# --------------------------------------------------------------------------
# Cash-flow analysis
# --------------------------------------------------------------------------


def _month_index(period: str) -> int:
    y, m = period.split("-")
    return int(y) * 12 + int(m)


def analyze_cashflow(sme) -> dict[str, Any]:
    records = sorted(sme.financials, key=lambda r: r.period)
    if not records:
        return {
            "sme_id": sme.id,
            "months_available": 0,
            "latest_period": None,
            "avg_monthly_revenue": 0.0,
            "revenue_volatility": 0.0,
            "avg_net_cashflow": 0.0,
            "avg_expense_ratio": 0.0,
            "liquidity_buffer_months": 0.0,
            "avg_loan_repayment": 0.0,
            "digital_share": 0.0,
            "forecast": [],
            "sources": [],
            "quality": {"score": 0, "months_available": 0, "verified_sources": [], "notes": ["No financial records submitted yet."]},
        }
    # Use at most the most recent 12 records.
    recs = records[-12:]
    rev = np.array([max(r.revenue, 0.0) for r in recs])
    opex = np.array([max(r.operating_expenses, 0.0) for r in recs])
    repay = np.array([max(r.loan_repayments, 0.0) for r in recs])
    cash = np.array([max(r.cash_balance, 0.0) for r in recs])
    digi = np.array([max(r.digital_inflow, 0.0) for r in recs])

    avg_rev = float(rev.mean())
    avg_opex = float(opex.mean())
    avg_net = float((rev - opex - repay).mean())
    vol = float(rev.std(ddof=0) / avg_rev) if avg_rev > 0 else 0.0
    exp_ratio = float(avg_opex / avg_rev) if avg_rev > 0 else 0.0
    liq = float(cash[-1] / avg_opex) if avg_opex > 0 else 0.0
    digi_share = float(np.clip(digi.sum() / rev.sum(), 0, 1)) if rev.sum() > 0 else 0.0
    sources = sorted({r.source for r in recs})

    # Trend and 3-month forecast from up to 6 recent months (robust linear trend, bounded).
    trend = 0.0
    if len(recs) >= 6:
        prev = float(rev[-6:-3].mean())
        recent = float(rev[-3:].mean())
        if prev > 0:
            trend = float(np.clip(recent / prev - 1.0, -0.6, 0.8))
    elif len(recs) >= 3:
        prev = float(rev[:-1].mean())
        if prev > 0:
            trend = float(np.clip(rev[-1] / prev - 1.0, -0.6, 0.8))

    forecast = []
    if len(recs) >= 3:
        x = np.arange(len(recs), dtype=float)
        if len(recs) >= 4:
            slope, intercept = np.polyfit(x[-6:], rev[-6:], 1)
        else:
            slope = (rev[-1] - rev[0]) / max(len(recs) - 1, 1)
            intercept = rev[-1] - slope * x[-1]
        slope = float(np.clip(slope, -0.35 * avg_rev, 0.35 * avg_rev))
        last_idx = _month_index(recs[-1].period)
        for step in range(1, 4):
            idx = last_idx + step
            y, m = divmod(idx - 1, 12)
            pred = max(0.0, float(intercept + slope * (len(recs) - 1 + step)))
            forecast.append({"period": f"{y:04d}-{m + 1:02d}", "predicted_revenue": round(pred, 2), "predicted_expenses": round(float(avg_opex * (1 + 0.4 * trend * step / 3)), 2)})

    verified = [s for s in sources if s in ("bank_statement", "mobile_money")]
    quality = {
        "months_available": len(recs),
        "verified_sources": verified,
        "score": int(min(100, len(recs) * 6 + len(verified) * 12 + (10 if len(recs) >= 6 else 0))),
        "notes": [],
    }
    if len(recs) < 6:
        quality["notes"].append("Fewer than 6 months of records — confidence in volatility and trend is limited.")
    if not verified:
        quality["notes"].append("All records are self-declared. Bank or mobile-money statements would raise data confidence but are not mandatory.")
    if sme.digital_payments_share > 0.2 and digi_share == 0:
        quality["notes"].append("Digital inflow is not reflected in the submitted records despite declared digital adoption.")

    return {
        "sme_id": sme.id,
        "months_available": len(recs),
        "latest_period": recs[-1].period,
        "avg_monthly_revenue": round(avg_rev, 2),
        "revenue_volatility": round(vol, 4),
        "avg_net_cashflow": round(avg_net, 2),
        "avg_expense_ratio": round(exp_ratio, 4),
        "liquidity_buffer_months": round(liq, 2),
        "avg_loan_repayment": round(float(repay.mean()), 2),
        "digital_share": round(digi_share, 4),
        "revenue_trend": round(trend, 4),
        "forecast": forecast,
        "sources": sources,
        "quality": quality,
    }


# --------------------------------------------------------------------------
# Credit assessment
# --------------------------------------------------------------------------


def annuity_installment(principal: float, annual_rate_pct: float, months: int) -> float:
    if months <= 0:
        return 0.0
    r = (annual_rate_pct / 100.0) / 12.0
    if r == 0:
        return principal / months
    return principal * r / (1.0 - (1.0 + r) ** (-months))


def max_loan_from_installment(installment: float, annual_rate_pct: float, months: int) -> float:
    if installment <= 0 or months <= 0:
        return 0.0
    r = (annual_rate_pct / 100.0) / 12.0
    if r == 0:
        return installment * months
    return installment * (1.0 - (1.0 + r) ** (-months)) / r


def _fmt_value(feature: str, value: float) -> str:
    if feature in ("monthly_revenue_log",):
        return f"ETB {math.expm1(value):,.0f}/month"
    if feature in ("employees_log",):
        return f"{math.expm1(value):.0f} employees"
    if feature in ("months_of_data", "owner_experience_years", "business_age_years"):
        return f"{value:.1f}"
    if feature in ("has_license", "fayda_linked"):
        return "Yes" if value >= 0.5 else "No"
    if feature == "formalization_score":
        if value >= 0.9:
            return "Formal"
        return "Semi-formal" if value >= 0.4 else "Informal"
    if feature in ("digital_share", "expense_ratio", "collateral_coverage"):
        return f"{value * 100:.0f}%"
    if feature in ("liquidity_months", "savings_months", "installment_ratio", "existing_repayment_ratio", "loan_to_annual_revenue"):
        return f"{value:.2f}"
    if feature == "revenue_trend":
        return f"{value * 100:+.1f}%"
    return f"{value:.2f}"


def _build_feature_row(sme, cf: dict[str, Any], requested_amount: float, tenor_months: int, annual_rate: float) -> tuple[dict[str, float], dict[str, Any]]:
    avg_rev = cf["avg_monthly_revenue"]
    avg_opex = avg_rev * cf["avg_expense_ratio"]
    annual_revenue = max(avg_rev * 12, 1.0)
    today = date.today()
    age = max(0.5, (today.year + today.month / 12.0) - sme.established_year)
    installment = annuity_installment(requested_amount, annual_rate, tenor_months)
    row = {
        "business_age_years": float(age),
        "monthly_revenue_log": float(math.log1p(avg_rev)),
        "months_of_data": float(cf["months_available"]),
        "revenue_volatility": float(np.clip(cf["revenue_volatility"], 0.04, 1.6)),
        "expense_ratio": float(np.clip(cf["avg_expense_ratio"], 0.25, 0.98)) if avg_rev > 0 else 0.9,
        "net_margin": float(np.clip(cf["avg_net_cashflow"] / avg_rev, -0.35, 0.55)) if avg_rev > 0 else -0.2,
        "liquidity_months": float(np.clip(cf["liquidity_buffer_months"], 0, 12)),
        "savings_months": float(np.clip(sme.savings_balance / avg_opex, 0, 8)) if avg_opex > 0 else 0.0,
        "digital_share": float(np.clip(max(cf["digital_share"], sme.digital_payments_share), 0, 1)),
        "digital_months_log": float(math.log1p(max(sme.mobile_money_months, 0))),
        "existing_repayment_ratio": float(np.clip(sme.existing_monthly_repayment / max(avg_rev, 1), 0, 1)),
        "loan_to_annual_revenue": float(np.clip(requested_amount / annual_revenue, 0, 10)),
        "installment_ratio": float(np.clip(installment / max(avg_rev, 1), 0, 3)),
        "employees_log": float(math.log1p(max(sme.employees, 1))),
        "owner_experience_years": float(max(sme.owner_experience_years, 0)),
        "formalization_score": FORMALIZATION_SCORE.get(sme.formalization, 0.55),
        "has_license": 1.0 if sme.has_license else 0.0,
        "fayda_linked": 1.0 if sme.fayda_linked else 0.0,
        "collateral_coverage": float(np.clip(sme.collateral_value / max(requested_amount, 1), 0, 3)),
        "supplier_concentration": float(np.clip(sme.supplier_concentration, 0, 1)),
        "seasonality_strength": float(np.clip(sme.seasonality_strength, 0, 1)),
        "sector_risk": float(SECTOR_RISK.get(sme.sector, 0.45)),
        "revenue_trend": float(np.clip(cf.get("revenue_trend", 0.0), -0.6, 0.8)),
    }
    return row, {"installment": installment, "avg_opex": avg_opex}


def detect_inconsistencies(sme, cf: dict[str, Any], requested_amount: float, annual_rate: float, tenor_months: int, dscr: float) -> list[dict[str, Any]]:
    flags: list[dict[str, Any]] = []
    recs = sorted(sme.financials, key=lambda r: r.period)
    avg_rev = cf["avg_monthly_revenue"]

    def add(code: str, severity: str, message: str):
        flags.append({"code": code, "severity": severity, "message": message})

    # Period coverage gaps
    if len(recs) >= 2:
        idxs = [_month_index(r.period) for r in recs]
        gaps = sum(1 for a, b in zip(idxs, idxs[1:]) if b - a > 1)
        if gaps > 0:
            add("record_gaps", "medium", f"Monthly records have {gaps} gap(s); missing months were not imputed.")

    # Digital inflow exceeding declared revenue
    for r in recs:
        if r.digital_inflow > r.revenue * 1.05 + 1:
            add("inflow_exceeds_revenue", "high", f"Digital inflow (ETB {r.digital_inflow:,.0f}) exceeds declared revenue (ETB {r.revenue:,.0f}) in {r.period}.")
            break

    # Revenue spikes
    if len(recs) >= 4 and avg_rev > 0:
        last = recs[-1].revenue
        prior = float(np.mean([r.revenue for r in recs[-4:-1]]))
        if prior > 0 and last > prior * 2.5:
            add("revenue_spike", "medium", f"Latest month revenue (ETB {last:,.0f}) is more than 2.5x the prior 3-month average (ETB {prior:,.0f}).")

    # Round-number declarations
    if len(recs) >= 3:
        def is_round(v: float) -> bool:
            return v >= 50_000 and v % 50_000 == 0
        round_count = sum(1 for r in recs if is_round(r.revenue) and is_round(r.operating_expenses))
        if round_count >= max(3, int(0.8 * len(recs))):
            add("round_figures", "low", "Revenue and expenses are round multiples of ETB 50,000 in most months — typical of estimates rather than books.")

    # Revenue per employee sanity
    if sme.employees > 0 and avg_rev / sme.employees > 3_000_000:
        add("revenue_per_employee", "medium", f"Monthly revenue per employee (ETB {avg_rev / sme.employees:,.0f}) is unusually high for a {sme.sector} business.")
    if sme.employees > 60 and avg_rev < 30_000:
        add("employees_vs_revenue", "medium", "Reported headcount is high relative to declared revenue.")

    # Debt service strain
    if avg_rev > 0 and sme.existing_monthly_repayment / avg_rev > 0.45:
        add("debt_service_strain", "high", "Existing monthly repayments absorb more than 45% of declared revenue.")

    # Negative operating margin
    if cf["avg_expense_ratio"] > 0.98 and avg_rev > 0:
        add("negative_margin", "high", "Operating expenses exceed revenue on average — repayment capacity is not demonstrated.")

    # Documentation gaps
    if not sme.has_license:
        add("no_license", "low", "No business licence recorded; verification requires alternative evidence.")
    if not sme.fayda_linked:
        add("no_fayda", "info", "Not linked to a Fayda digital ID; identity is self-declared.")
    if sme.formalization == "informal":
        add("informal", "info", "Business is informal; assessment relies more heavily on cash-flow and digital evidence.")

    # Affordability mismatch
    if dscr < 0.95:
        add("affordability_gap", "high", f"Indicative DSCR is {dscr:.2f}; free cash flow does not cover the proposed instalment.")

    # Large loan relative to revenue
    if avg_rev > 0 and requested_amount > avg_rev * 24:
        add("large_ticket", "medium", "Requested amount is more than 2 years of declared revenue.")

    order = {"high": 0, "medium": 1, "low": 2, "info": 3}
    flags.sort(key=lambda f: order.get(f["severity"], 9))
    return flags


def run_credit_assessment(sme, requested_amount: float, tenor_months: int, purpose: str | None, annual_rate: float = 14.0) -> dict[str, Any]:
    bundle = credit_bundle()
    model = bundle["model"]
    scaler = bundle["scaler"]
    features = bundle["features"]
    metrics = bundle["metrics"]

    cf = analyze_cashflow(sme)
    row, extra = _build_feature_row(sme, cf, requested_amount, tenor_months, annual_rate)
    installment = extra["installment"]
    avg_rev = cf["avg_monthly_revenue"]

    x = np.array([[row[f] for f in features]], dtype=float)
    z = scaler.transform(x)[0]
    coefs = model.coef_[0]
    contributions = coefs * z  # log-odds contribution to default risk
    pd_score = float(model.predict_proba(scaler.transform(x))[0, 1])

    # Affordability
    free_cash = float(avg_rev - extra["avg_opex"] - sme.existing_monthly_repayment)
    dscr = free_cash / installment if installment > 0 else 0.0
    max_inst = max(free_cash, 0.0) / 1.25
    max_amount = max_loan_from_installment(max_inst, annual_rate, tenor_months)
    collateral_coverage = sme.collateral_value / requested_amount if requested_amount > 0 else 0.0

    # Score, band
    credit_score = int(round(300 + 550 * (1 - pd_score)))
    bands = metrics["risk_bands"]
    band = next((b for b in bands if b["pd_min"] <= pd_score < b["pd_max"]), bands[-1])

    flags = detect_inconsistencies(sme, cf, requested_amount, annual_rate, tenor_months, dscr)
    has_high_flag = any(f["severity"] == "high" for f in flags)

    # Advisory recommendation (human decides)
    if pd_score < 0.10 and dscr >= 1.30:
        rec = "approve"
    elif pd_score < 0.18 and dscr >= 1.10:
        rec = "approve_with_conditions"
    elif pd_score < 0.32 and dscr >= 0.95:
        rec = "refer"
    elif pd_score < 0.42 and dscr >= 0.85:
        rec = "refer_affordability_restructure"
    else:
        rec = "decline"
    if dscr < 0.8 and rec in ("approve", "approve_with_conditions"):
        rec = "refer_affordability_restructure"
    if flags and flags[0]["code"] in ("inflow_exceeds_revenue", "revenue_spike", "round_figures") and rec in ("approve", "approve_with_conditions"):
        rec = "refer_verification"
    if rec == "refer_affordability_restructure" and max_amount > 0:
        rec = "refer"
    if rec == "refer_verification":
        rec = "refer"

    # Explainability: top factors by absolute contribution
    factors = []
    total_abs = float(np.sum(np.abs(contributions))) or 1.0
    for i, f in enumerate(features):
        c = float(contributions[i])
        factors.append(
            {
                "feature": f,
                "label": FEATURE_LABELS.get(f, f),
                "value": _fmt_value(f, row[f]),
                "impact_log_odds": round(c, 4),
                "impact_weight": round(abs(c) / total_abs, 4),
                "direction": "increases_risk" if c > 0 else "reduces_risk",
            }
        )
    factors.sort(key=lambda d: abs(d["impact_log_odds"]), reverse=True)
    top_factors = factors[:7]

    positives = [f for f in factors if f["direction"] == "reduces_risk"][:3]
    concerns = [f for f in factors if f["direction"] == "increases_risk"][:3]

    # Data quality & completeness
    completeness_fields = [
        ("business_name", bool(sme.business_name)),
        ("sector", bool(sme.sector)),
        ("region", bool(sme.region)),
        ("phone", bool(sme.phone)),
        ("tin", bool(sme.tin)),
        ("has_license", bool(sme.has_license)),
        ("fayda_linked", bool(sme.fayda_linked)),
        ("owner_experience_years", sme.owner_experience_years is not None),
        ("financial_records", cf["months_available"] >= 3),
        ("collateral_value", sme.collateral_value > 0),
        ("verified_source", len(cf["quality"]["verified_sources"]) > 0),
        ("consent", sme.consent_given_at is not None),
    ]
    filled = sum(1 for _, ok in completeness_fields if ok)
    data_quality = {
        "completeness_pct": int(round(100 * filled / len(completeness_fields))),
        "months_of_data": cf["months_available"],
        "verified_sources": cf["quality"]["verified_sources"],
        "quality_score": cf["quality"]["score"],
        "missing": [name for name, ok in completeness_fields if not ok],
        "notes": cf["quality"]["notes"],
        "consent_recorded": sme.consent_given_at is not None,
    }

    # Narrative
    band_phrase = band["label"].lower()
    narrative = (
        f"Indicative 12-month probability of default is {pd_score * 100:.1f}% "
        f"({band['label']} risk, score {credit_score}/850) for ETB {requested_amount:,.0f} over {tenor_months} months at an assumed {annual_rate:.1f}% p.a. "
        f"Average monthly revenue is ETB {avg_rev:,.0f} with a cash buffer of {cf['liquidity_buffer_months']:.1f} months of expenses. "
        f"The proposed instalment of ETB {installment:,.0f}/month gives an indicative DSCR of {dscr:.2f} against free cash flow of ETB {free_cash:,.0f}/month. "
        f"Strongest risk-reducing signals: {', '.join(f['label'].lower() for f in positives) or 'none'}. "
        f"Main concerns: {', '.join(f['label'].lower() for f in concerns) or 'none'}."
    )
    if flags:
        narrative += f" {len(flags)} risk flag(s) raised for officer verification; see list."

    return {
        "pd_score": round(pd_score, 4),
        "credit_score": credit_score,
        "risk_band": band["band"],
        "risk_label": band["label"],
        "recommendation": rec,
        "model_version": bundle["version"],
        "metrics_snapshot": {
            "roc_auc": metrics["metrics_primary"]["roc_auc"],
            "pr_auc": metrics["metrics_primary"]["pr_auc"],
            "brier": metrics["metrics_primary"]["brier"],
            "trained_on": "synthetic",
            "note": "Metrics are on synthetic data and do not establish real-world accuracy.",
        },
        "factors": top_factors,
        "all_factors": factors,
        "risk_flags": flags,
        "data_quality": data_quality,
        "affordability": {
            "assumed_annual_rate_pct": annual_rate,
            "monthly_instalment": round(installment, 2),
            "monthly_free_cashflow": round(free_cash, 2),
            "dscr": round(dscr, 2),
            "min_dscr_policy": 1.25,
            "max_sustainable_instalment": round(max_inst, 2),
            "max_sustainable_amount_at_tenor": round(max_amount, 2),
            "collateral_value": round(sme.collateral_value, 2),
            "collateral_coverage": round(collateral_coverage, 2),
            "collateral_gap": round(max(0.0, requested_amount - sme.collateral_value), 2),
            "note": "Indicative only; final pricing and collateral policy are the lender's.",
        },
        "cashflow_summary": cf,
        "narrative": narrative,
        "has_high_severity_flag": has_high_flag,
    }


# --------------------------------------------------------------------------
# Project delay risk
# --------------------------------------------------------------------------


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def project_features(project, today: date | None = None) -> dict[str, float]:
    today = today or date.today()
    total_days = max(1, (project.end_date - project.start_date).days)
    elapsed = _clamp((today - project.start_date).days / total_days, 0.0, 1.1)
    expected = min(elapsed, 1.0) * 100.0
    ms = list(project.milestones)
    total_budget_ms = sum(m.planned_budget for m in ms) or 1.0
    actual_progress = sum(m.progress_percent * m.planned_budget for m in ms) / total_budget_ms
    if project.status == "completed":
        actual_progress = 100.0
    progress_gap = max(0.0, expected - actual_progress)
    spent = sum(e.amount for e in project.expenses)
    spend_pct = spent / project.approved_budget * 100.0 if project.approved_budget > 0 else 0.0
    budget_util_gap = spend_pct - actual_progress
    overdue = sum(1 for m in ms if m.planned_end < today and m.status != "completed" and m.progress_percent < 100)
    overdue_ratio = overdue / len(ms) if ms else 0.0
    started_ms = sum(1 for m in ms if m.planned_start <= today) or 1
    report_ratio = _clamp(len(project.reports) / started_ms, 0.0, 1.0)
    # Evidence gap: milestones that show progress but have no evidence attached.
    verified_or_present = sum(1 for m in ms if m.progress_percent > 0 and any(e.milestone_id == m.id for e in project.evidence))
    progressed = sum(1 for m in ms if m.progress_percent > 0) or 0
    evidence_gap = 1.0 - (verified_or_present / progressed) if progressed else 0.5
    flagged = sum(1 for e in project.expenses if (e.anomaly_flags or []))
    anomaly_ratio = flagged / len(project.expenses) if project.expenses else 0.0
    lag = 0.0
    try:
        lag = float(max(0, (project.start_date - project.created_at.date()).days))
    except Exception:
        lag = 0.0
    return {
        "budget_log": float(math.log1p(max(project.approved_budget, 1))),
        "planned_duration_days": float(total_days),
        "elapsed_ratio": float(elapsed),
        "progress_gap": float(progress_gap),
        "budget_utilization_gap": float(budget_util_gap),
        "overdue_milestone_ratio": float(overdue_ratio),
        "report_ratio": float(report_ratio),
        "evidence_gap_ratio": float(_clamp(evidence_gap, 0, 1)),
        "anomaly_ratio": float(anomaly_ratio),
        "disbursement_lag_days": float(min(lag, 180)),
        "sector_risk": float(SECTOR_RISK.get(project.sector, 0.45)),
        "region_access_risk": float(REGION_ACCESS_RISK.get(project.region, 0.45)),
        "_actual_progress": round(actual_progress, 1),
        "_expected_progress": round(expected, 1),
        "_spend_pct": round(spend_pct, 1),
        "_overdue_count": overdue,
        "_flagged_expenses": flagged,
        "_lag": lag,
    }


def assess_project_risk(project, today: date | None = None) -> dict[str, Any]:
    bundle = delay_bundle()
    feats = project_features(project, today)
    x = np.array([[feats[f] for f in bundle["features"]]], dtype=float)
    prob = float(bundle["model"].predict_proba(x)[0, 1])
    level = "high" if prob >= 0.6 else "medium" if prob >= 0.4 else "low"
    factors = []
    def add(label: str, value: str, flag: str):
        factors.append({"label": label, "value": value, "status": flag})
    add("Schedule variance", f"{feats['_actual_progress']:.0f}% actual vs {feats['_expected_progress']:.0f}% expected", "bad" if feats["progress_gap"] > 15 else "ok")
    add("Budget utilisation", f"{feats['_spend_pct']:.0f}% spent vs {feats['_actual_progress']:.0f}% progress", "bad" if feats["budget_utilization_gap"] > 20 else "ok")
    add("Overdue milestones", f"{feats['_overdue_count']} of {len(project.milestones)}", "bad" if feats["_overdue_count"] > 0 else "ok")
    add("Progress reporting", f"{int(round(feats['report_ratio'] * 100))}% of expected reports submitted", "bad" if feats["report_ratio"] < 0.5 else "ok")
    add("Evidence coverage", f"{int(round((1 - feats['evidence_gap_ratio']) * 100))}% of active milestones have evidence", "bad" if feats["evidence_gap_ratio"] > 0.5 else "ok")
    add("Expense anomalies", f"{feats['_flagged_expenses']} flagged expense(s)", "bad" if feats["_flagged_expenses"] > 0 else "ok")
    return {
        "delay_risk": round(prob, 4),
        "risk_level": level,
        "risk_factors": factors,
        "progress": {
            "actual_progress": feats["_actual_progress"],
            "expected_progress": feats["_expected_progress"],
            "schedule_variance": round(feats["_actual_progress"] - feats["_expected_progress"], 1),
            "spend_pct": feats["_spend_pct"],
            "spent": round(sum(e.amount for e in project.expenses), 2),
            "budget": project.approved_budget,
            "overdue_milestones": feats["_overdue_count"],
            "report_ratio": round(feats["report_ratio"], 2),
            "evidence_gap_ratio": round(feats["evidence_gap_ratio"], 2),
            "elapsed_ratio": round(feats["elapsed_ratio"], 2),
        },
        "model_version": bundle["version"],
        "model_metrics": bundle["metrics"]["metrics_primary"],
    }


# --------------------------------------------------------------------------
# Expense anomaly detection
# --------------------------------------------------------------------------

CATEGORY_SEVERITY = {"high": 0, "medium": 1, "low": 2}


def score_expense(project, *, amount: float, category: str, vendor: str, expense_date: date, invoice_number: str | None, milestone_id: int | None = None) -> dict[str, Any]:
    bundle = anomaly_bundle()
    existing = list(project.expenses)
    cat_amounts = [e.amount for e in existing if e.category == category]
    if len(cat_amounts) >= 2:
        ref_median = float(np.median(cat_amounts))
    else:
        ref_median = project.approved_budget * 0.08 if project.approved_budget > 0 else amount
    rel_median = amount / max(ref_median, 1.0)
    rel_budget = amount / max(project.approved_budget, 1.0)
    total_days = max(1, (project.end_date - project.start_date).days)
    phase = _clamp((expense_date - project.start_date).days / total_days, 0.0, 1.0)
    rounded = 1.0 if (amount >= 100_000 and amount % 100_000 == 0) else 0.0
    x = np.array([[math.log(rel_budget * 1000 + 1e-6), math.log(max(rel_median, 1e-6)), phase, rounded]], dtype=float)
    raw = float(-bundle["model"].decision_function(x)[0])
    stat_score = float(1.0 / (1.0 + math.exp(-2.4 * raw)))

    flags: list[dict[str, str]] = []
    def add(code: str, severity: str, message: str):
        flags.append({"code": code, "severity": severity, "message": message})

    if rel_budget > 0.25:
        add("large_relative_to_budget", "high", f"Expense is {rel_budget * 100:.0f}% of the whole project budget.")
    if rel_median > 3.0:
        add("category_outlier", "medium", f"Amount is {rel_median:.1f}x the typical expense in '{category}' for this project.")
    if invoice_number:
        for e in existing:
            if e.invoice_number and e.invoice_number.strip().lower() == invoice_number.strip().lower():
                add("duplicate_invoice", "high", f"Invoice number {invoice_number} is already recorded on expense #{e.id}.")
                break
    for e in existing:
        if e.amount == amount and e.vendor.strip().lower() == vendor.strip().lower() and e.expense_date == expense_date:
            add("duplicate_entry", "high", f"Same amount, vendor and date already recorded on expense #{e.id}.")
            break
    if rounded:
        add("round_amount", "low", f"Amount is a round multiple of ETB 100,000 ({amount:,.0f}).")
    if expense_date < project.start_date or expense_date > project.end_date:
        add("outside_project_window", "medium", "Expense date falls outside the project period.")
    if milestone_id is not None:
        ms = next((m for m in project.milestones if m.id == milestone_id), None)
        if ms is not None:
            ms_spent = sum(e.amount for e in existing if e.milestone_id == milestone_id)
            if ms_spent + amount > ms.planned_budget * 1.1:
                add("milestone_over_budget", "high", f"Milestone '{ms.title}' would exceed its planned budget (spent ETB {ms_spent:,.0f} + this ETB {amount:,.0f} vs budget ETB {ms.planned_budget:,.0f}).")
    if stat_score >= 0.72 and not flags:
        add("statistical_outlier", "medium", f"Expense shape is unusual for this project (anomaly score {stat_score:.2f}); request the receipt and verify the vendor.")
    flags.sort(key=lambda f: CATEGORY_SEVERITY.get(f["severity"], 9))
    return {"anomaly_score": round(stat_score, 4), "flags": flags}


# --------------------------------------------------------------------------
# Matching
# --------------------------------------------------------------------------


def match_sme_to_opportunity(sme, opp, months_operating: float) -> dict[str, Any]:
    reasons: list[str] = []
    gaps: list[str] = []
    score = 0

    hard_gap = False
    sectors = opp.sectors or ["all"]
    if "all" in sectors or sme.sector in sectors:
        score += 28
        reasons.append(f"Sector fit: {sme.sector}")
    else:
        gaps.append(f"Only open to: {', '.join(sectors)}")
        hard_gap = True

    regions = opp.regions or ["all"]
    if "all" in regions or sme.region in regions:
        score += 14
        reasons.append(f"Region covered: {sme.region}")
    else:
        gaps.append(f"Limited to: {', '.join(regions)}")
        hard_gap = True

    segments = opp.target_segments or []
    if segments:
        matched_seg = []
        if "women_owned" in segments and sme.women_owned:
            matched_seg.append("women-owned")
        if "youth_owned" in segments and sme.youth_owned:
            matched_seg.append("youth-owned")
        if "formal" in segments and sme.formalization == "formal":
            matched_seg.append("formal")
        if matched_seg:
            score += 14
            reasons.append(f"Priority segment: {', '.join(matched_seg)}")
        else:
            gaps.append("This window prioritises: " + ", ".join(s.replace('_', ' ') for s in segments))
    else:
        score += 8

    # Ticket-size fit against a prudent borrowing capacity (up to 40% of annual revenue, >= 50k).
    annual_rev = 0.0
    if sme.financials:
        recent = sorted(sme.financials, key=lambda r: r.period)[-6:]
        annual_rev = float(np.mean([r.revenue for r in recent])) * 12
    capacity = max(50_000.0, annual_rev * 0.4)
    if opp.min_amount <= capacity:
        if capacity >= opp.max_amount:
            score += 14
            reasons.append("Typical ticket size fits your revenue")
        else:
            score += 8
            reasons.append(f"Partially fits: indicative capacity ~ETB {capacity:,.0f}")
    else:
        gaps.append(f"Minimum ticket (ETB {opp.min_amount:,.0f}) is above indicative capacity (~ETB {capacity:,.0f})")
        hard_gap = True

    if len(sme.financials) >= 3:
        score += 8
        reasons.append("Cash-flow records available")
    else:
        gaps.append("At least 3 months of cash-flow records needed")

    if sme.verification_status == "verified":
        score += 8
        reasons.append("Business profile verified")
    elif sme.verification_status == "pending":
        gaps.append("Business verification pending")

    if sme.consent_given_at is not None:
        score += 4

    # Eligibility gates
    if months_operating < opp.min_months_operating:
        gaps.append(f"Requires {opp.min_months_operating} months operating (yours: {int(months_operating)})")
        hard_gap = True
    if opp.requires_license and not sme.has_license:
        gaps.append("Valid business licence required")
        hard_gap = True

    score = int(max(0, min(100, score)))
    return {"score": score, "reasons": reasons, "gaps": gaps, "eligible": not hard_gap}
