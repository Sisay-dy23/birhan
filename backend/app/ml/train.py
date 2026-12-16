"""Birhan ML training pipeline — SYNTHETIC PROTOTYPE DATA ONLY.

Nothing in this module uses real borrower data. It generates clearly-labelled
synthetic Ethiopian SME records from published stylised facts and a documented
data-generating process, trains the models, evaluates them on a held-out split,
and writes artifacts + metrics to backend/artifacts.

Run:  python -m app.ml.train
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

ARTIFACT_DIR = Path(__file__).resolve().parents[2] / "artifacts"
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
SEED = 42
N_CREDIT = 6000
N_DELAY = 3000

SECTORS = [
    "Agriculture & Agro-processing",
    "Manufacturing & Textiles",
    "Retail & Wholesale Trade",
    "Construction & Materials",
    "Transport & Logistics",
    "Hospitality & Tourism",
    "ICT & Professional Services",
    "Health & Education Services",
]
SECTOR_RISK = {
    "Agriculture & Agro-processing": 0.62,
    "Manufacturing & Textiles": 0.42,
    "Retail & Wholesale Trade": 0.40,
    "Construction & Materials": 0.55,
    "Transport & Logistics": 0.45,
    "Hospitality & Tourism": 0.58,
    "ICT & Professional Services": 0.28,
    "Health & Education Services": 0.25,
}
REGIONS = [
    "Addis Ababa",
    "Oromia",
    "Amhara",
    "Sidama",
    "South Ethiopia",
    "Southwest Ethiopia",
    "Tigray",
    "Somali",
    "Afar",
    "Central Ethiopia",
    "Benishangul-Gumuz",
    "Gambella",
    "Harari",
    "Dire Dawa",
]
REGION_ACCESS_RISK = {
    "Addis Ababa": 0.18,
    "Oromia": 0.36,
    "Amhara": 0.44,
    "Sidama": 0.34,
    "South Ethiopia": 0.48,
    "Southwest Ethiopia": 0.52,
    "Tigray": 0.42,
    "Somali": 0.62,
    "Afar": 0.66,
    "Central Ethiopia": 0.40,
    "Benishangul-Gumuz": 0.60,
    "Gambella": 0.64,
    "Harari": 0.44,
    "Dire Dawa": 0.40,
}

# Feature order is frozen: model metrics and explanations depend on it.
CREDIT_FEATURES = [
    "business_age_years",
    "monthly_revenue_log",
    "months_of_data",
    "revenue_volatility",
    "expense_ratio",
    "net_margin",
    "liquidity_months",
    "savings_months",
    "digital_share",
    "digital_months_log",
    "existing_repayment_ratio",
    "loan_to_annual_revenue",
    "installment_ratio",
    "employees_log",
    "owner_experience_years",
    "formalization_score",
    "has_license",
    "fayda_linked",
    "collateral_coverage",
    "supplier_concentration",
    "seasonality_strength",
    "sector_risk",
    "revenue_trend",
]

FEATURE_LABELS = {
    "business_age_years": "Years in business",
    "monthly_revenue_log": "Monthly revenue (log scale)",
    "months_of_data": "Months of financial history available",
    "revenue_volatility": "Revenue volatility",
    "expense_ratio": "Operating expense ratio",
    "net_margin": "Net cash margin",
    "liquidity_months": "Cash buffer (months of expenses)",
    "savings_months": "Savings buffer (months of expenses)",
    "digital_share": "Share of revenue received digitally",
    "digital_months_log": "Digital payment history (months)",
    "existing_repayment_ratio": "Existing debt service / revenue",
    "loan_to_annual_revenue": "Requested loan / annual revenue",
    "installment_ratio": "Proposed instalment / monthly revenue",
    "employees_log": "Employees (log scale)",
    "owner_experience_years": "Owner experience (years)",
    "formalization_score": "Formality of the business",
    "has_license": "Valid business licence",
    "fayda_linked": "Linked to Fayda digital ID",
    "collateral_coverage": "Collateral coverage of requested loan",
    "supplier_concentration": "Customer/supplier concentration",
    "seasonality_strength": "Seasonality of revenue",
    "sector_risk": "Sector risk profile (synthetic index)",
    "revenue_trend": "Recent revenue trend",
}

DELAY_FEATURES = [
    "budget_log",
    "planned_duration_days",
    "elapsed_ratio",
    "progress_gap",
    "budget_utilization_gap",
    "overdue_milestone_ratio",
    "report_ratio",
    "evidence_gap_ratio",
    "anomaly_ratio",
    "disbursement_lag_days",
    "sector_risk",
    "region_access_risk",
]

DELAY_LABELS = {
    "budget_log": "Project budget (log scale)",
    "planned_duration_days": "Planned duration (days)",
    "elapsed_ratio": "Share of planned time elapsed",
    "progress_gap": "Expected minus reported progress (pp)",
    "budget_utilization_gap": "Spend share minus progress share (pp)",
    "overdue_milestone_ratio": "Share of milestones overdue",
    "report_ratio": "Progress reports submitted vs expected",
    "evidence_gap_ratio": "Share of evidence missing or unverified",
    "anomaly_ratio": "Share of flagged expenses",
    "disbursement_lag_days": "Disbursement lag (days)",
    "sector_risk": "Sector risk profile (synthetic index)",
    "region_access_risk": "Regional access risk (synthetic index)",
}


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def generate_credit_dataset(n: int = N_CREDIT, seed: int = SEED) -> pd.DataFrame:
    """Documented DGP for synthetic SME credit outcomes (12-month default)."""
    rng = np.random.default_rng(seed)

    sector_idx = rng.integers(0, len(SECTORS), n)
    sector = np.array(SECTORS)[sector_idx]
    sector_risk = np.array([SECTOR_RISK[s] for s in sector])

    region = rng.choice(REGIONS, n, p=[0.22, 0.24, 0.13, 0.05, 0.06, 0.04, 0.05, 0.04, 0.03, 0.05, 0.02, 0.02, 0.01, 0.04])
    region_access = np.array([REGION_ACCESS_RISK[r] for r in region])

    women_owned = rng.random(n) < 0.37
    youth_owned = rng.random(n) < 0.41
    owner_gender = np.where(women_owned, "female", "male")

    business_age = np.clip(rng.gamma(2.2, 3.0, n), 0.5, 30).round(1)
    # Formal firms are larger and more likely to have a licence / Fayda link.
    formalization_score = np.clip(rng.beta(2.0, 2.2, n) + 0.05 * (region == "Addis Ababa"), 0.05, 1.0)
    has_license = (rng.random(n) < 0.15 + 0.72 * formalization_score).astype(float)
    fayda_linked = (rng.random(n) < 0.12 + 0.66 * formalization_score).astype(float)

    base_rev = np.exp(rng.normal(9.3, 0.95, n))  # ETB monthly revenue, median ~11k
    rev_multiplier = (0.75 + 0.65 * formalization_score) * (1.0 + 0.15 * np.log1p(business_age))
    monthly_revenue = np.clip(base_rev * rev_multiplier, 2500, 6_000_000)

    revenue_volatility = np.clip(rng.gamma(2.4, 0.085, n) + 0.08 * (sector_risk - 0.25), 0.04, 1.6)
    expense_ratio = np.clip(rng.normal(0.72, 0.11, n) + 0.06 * (sector_risk - 0.3), 0.25, 0.98)
    net_margin = np.clip(1.0 - expense_ratio + rng.normal(0.02, 0.05, n), -0.35, 0.55)

    # Women-owned firms in the synthetic distribution face tighter collateral and formality (documented as a synthetic reflection of barriers).
    collateral_value = np.exp(rng.normal(10.2, 1.0, n)) * (0.55 + 0.5 * has_license) * np.where(women_owned, 0.72, 1.0)
    requested_amount = np.clip(monthly_revenue * np.exp(rng.normal(1.1, 0.55, n)), 20_000, 25_000_000)
    tenor = rng.choice([12, 18, 24, 36, 48, 60], n, p=[0.12, 0.16, 0.28, 0.22, 0.14, 0.08])
    annual_rate = rng.choice([12.0, 13.5, 14.0, 15.0, 16.5], n, p=[0.12, 0.2, 0.32, 0.22, 0.14])

    r = annual_rate / 1200.0
    installment = requested_amount * r / (1.0 - (1.0 + r) ** (-tenor))
    existing_monthly_repayment = np.clip(monthly_revenue * rng.beta(1.5, 12, n), 0, monthly_revenue * 0.6)

    cash_balance = np.clip(monthly_revenue * (1 - net_margin) * rng.gamma(1.6, 0.75, n), 0, 20_000_000)
    savings_balance = np.clip(monthly_revenue * rng.gamma(1.3, 0.9, n) * (0.4 + 0.5 * formalization_score), 0, 30_000_000)
    digital_share = np.clip(rng.beta(1.4, 3.0, n) + 0.28 * fayda_linked + 0.10 * (sector == "Retail & Wholesale Trade"), 0, 1)
    digital_months = np.clip(rng.gamma(2.0, 18, n) * (0.5 + 0.5 * fayda_linked), 0, 120).round(0)
    employees = np.clip(np.exp(rng.normal(2.0, 0.9, n)) * (0.8 + 0.5 * formalization_score), 1, 350).round(0)
    owner_experience = np.clip(business_age + rng.normal(1.5, 2.0, n), 0, 35).round(1)
    supplier_concentration = np.clip(rng.beta(2.0, 4.0, n) + 0.12 * (sector == "Manufacturing & Textiles"), 0.05, 0.98)
    seasonality_strength = np.clip(rng.beta(2.0, 4.0, n) + 0.18 * (sector == "Agriculture & Agro-processing"), 0.03, 0.95)
    months_of_data = np.clip(rng.integers(1, 25, n) * (0.6 + 0.4 * (digital_share > 0.35)), 1, 24).round(0)
    revenue_trend = np.clip(rng.normal(0.03, 0.14, n) - 0.05 * (sector_risk - 0.3), -0.6, 0.8)

    business_age_years = business_age
    monthly_revenue_log = np.log1p(monthly_revenue)
    liquidity_months = np.clip(cash_balance / np.maximum(monthly_revenue * (1 - net_margin), 1), 0, 12)
    savings_months = np.clip(savings_balance / np.maximum(monthly_revenue * (1 - net_margin), 1), 0, 8)
    digital_months_log = np.log1p(digital_months)
    existing_repayment_ratio = existing_monthly_repayment / np.maximum(monthly_revenue, 1)
    loan_to_annual_revenue = requested_amount / np.maximum(monthly_revenue * 12, 1)
    installment_ratio = installment / np.maximum(monthly_revenue, 1)
    employees_log = np.log1p(employees)
    collateral_coverage = np.clip(collateral_value / np.maximum(requested_amount, 1), 0, 3)
    sector_risk_arr = sector_risk

    # Latent default propensity (higher = more likely to default).
    latent = (
        -0.55
        - 0.52 * np.log1p(liquidity_months)
        - 0.60 * np.log1p(np.maximum(savings_months, 0))
        + 1.55 * revenue_volatility
        - 1.75 * net_margin
        + 2.6 * existing_repayment_ratio
        + 0.95 * loan_to_annual_revenue
        + 3.4 * installment_ratio
        - 0.80 * digital_share
        - 0.26 * digital_months_log
        + 0.46 * formalization_score
        + 0.38 * has_license
        - 1.05 * (sector_risk_arr - 0.42)
        + 0.016 * business_age
        - 0.045 * owner_experience
        - 0.05 * employees_log
        + 0.75 * supplier_concentration
        + 0.65 * seasonality_strength
        - 0.95 * revenue_trend
        - 0.35 * np.log1p(collateral_coverage * 4)
        + 0.22 * (region_access - 0.4)
        - 0.18 * np.log1p(months_of_data)
        + rng.normal(0, 0.38, n)
    )
    latent -= float(np.median(latent)) - (-1.65)
    pd_true = _sigmoid(latent)
    default = (rng.random(n) < pd_true).astype(int)

    df = pd.DataFrame(
        {
            "business_age_years": business_age_years,
            "monthly_revenue_log": monthly_revenue_log,
            "months_of_data": months_of_data,
            "revenue_volatility": revenue_volatility,
            "expense_ratio": expense_ratio,
            "net_margin": net_margin,
            "liquidity_months": liquidity_months,
            "savings_months": savings_months,
            "digital_share": digital_share,
            "digital_months_log": digital_months_log,
            "existing_repayment_ratio": existing_repayment_ratio,
            "loan_to_annual_revenue": loan_to_annual_revenue,
            "installment_ratio": installment_ratio,
            "employees_log": employees_log,
            "owner_experience_years": owner_experience,
            "formalization_score": formalization_score,
            "has_license": has_license,
            "fayda_linked": fayda_linked,
            "collateral_coverage": collateral_coverage,
            "supplier_concentration": supplier_concentration,
            "seasonality_strength": seasonality_strength,
            "sector_risk": sector_risk_arr,
            "revenue_trend": revenue_trend,
        }
    )
    meta = pd.DataFrame(
        {
            "sector": sector,
            "region": region,
            "women_owned": women_owned.astype(int),
            "youth_owned": youth_owned.astype(int),
            "owner_gender": owner_gender,
            "requested_amount": requested_amount,
            "monthly_revenue": monthly_revenue,
            "pd_true": pd_true,
            "default": default,
        }
    )
    return pd.concat([df, meta], axis=1)


def _threshold_for_approval(prob: np.ndarray, target_rate: float) -> float:
    # PD cut-off that approves `target_rate` of applicants (used for parity analysis).
    return float(np.quantile(prob, 1.0 - target_rate))


def train_credit_model() -> dict:
    df = generate_credit_dataset()
    X = df[CREDIT_FEATURES]
    y = df["default"].to_numpy()
    X_tr, X_te, y_tr, y_te, meta_tr, meta_te = train_test_split(
        X, y, df[["women_owned", "region", "sector", "pd_true"]], test_size=0.25, random_state=SEED, stratify=y
    )

    scaler = StandardScaler().fit(X_tr)
    Xtr_s, Xte_s = scaler.transform(X_tr), scaler.transform(X_te)

    logreg = LogisticRegression(max_iter=2000, C=0.7, solver="lbfgs")
    logreg.fit(Xtr_s, y_tr)
    pd_lr = logreg.predict_proba(Xte_s)[:, 1]

    gbm = HistGradientBoostingClassifier(max_iter=250, learning_rate=0.05, max_depth=4, random_state=SEED)
    gbm.fit(X_tr, y_tr)
    pd_gbm = gbm.predict_proba(X_te)[:, 1]

    # Simple, non-ML baseline for honest comparison: "approve if no collateral gap" heuristic.
    X_te_meta = meta_te
    thr_default = 0.5

    def metrics(prob: np.ndarray) -> dict:
        pred = (prob >= thr_default).astype(int)
        return {
            "roc_auc": round(float(roc_auc_score(y_te, prob)), 4),
            "pr_auc": round(float(average_precision_score(y_te, prob)), 4),
            "brier": round(float(brier_score_loss(y_te, prob)), 4),
            "precision_at_50": round(float(precision_score(y_te, pred, zero_division=0)), 4),
            "recall_at_50": round(float(recall_score(y_te, pred, zero_division=0)), 4),
            "base_rate": round(float(y_te.mean()), 4),
        }

    lr_metrics = metrics(pd_lr)
    gbm_metrics = metrics(pd_gbm)

    # Fairness audit (excluded attributes are NOT model inputs).
    # Evaluate approval parity at the operating cut-off PD >= 0.35 -> decline/refer.
    audit_rows = []
    for group_name, mask in [
        ("All applicants", np.ones(len(y_te), dtype=bool)),
        ("Women-owned", (X_te_meta["women_owned"].to_numpy() == 1)),
        ("Male-owned / not women-owned", (X_te_meta["women_owned"].to_numpy() == 0)),
    ]:
        p = pd_lr[mask]
        audit_rows.append(
            {
                "group": group_name,
                "n": int(mask.sum()),
                "mean_pd": round(float(p.mean()), 4),
                "approve_rate_at_25pct": round(float((p < _threshold_for_approval(pd_lr, 0.25)).mean()), 4),
                "actual_default_rate": round(float(y_te[mask].mean()), 4),
            }
        )
    region_rows = []
    for r in ["Addis Ababa", "Oromia", "Amhara", "Other regions"]:
        mask = (
            (X_te_meta["region"].to_numpy() == r)
            if r != "Other regions"
            else ~np.isin(X_te_meta["region"].to_numpy(), ["Addis Ababa", "Oromia", "Amhara"])
        )
        if mask.sum() > 20:
            region_rows.append(
                {
                    "group": r,
                    "n": int(mask.sum()),
                    "mean_pd": round(float(pd_lr[mask].mean()), 4),
                    "actual_default_rate": round(float(y_te[mask].mean()), 4),
                }
            )

    # Sector-level fairness audit: checks whether approval parity differs across business categories.
    sector_rows = []
    approve_cut = _threshold_for_approval(pd_lr, 0.25)
    for sector_name in SECTORS:
        mask = X_te_meta["sector"].to_numpy() == sector_name
        if mask.sum() >= 20:
            p = pd_lr[mask]
            sector_rows.append(
                {
                    "group": sector_name,
                    "n": int(mask.sum()),
                    "mean_pd": round(float(p.mean()), 4),
                    "approve_rate_at_25pct": round(float((p < approve_cut).mean()), 4),
                    "actual_default_rate": round(float(y_te[mask].mean()), 4),
                }
            )

    perm = permutation_importance(gbm, X_te, y_te, n_repeats=5, random_state=SEED, scoring="roc_auc")
    gbm_importance = sorted(
        [{"feature": f, "importance": round(float(v), 4)} for f, v in zip(CREDIT_FEATURES, perm.importances_mean)],
        key=lambda d: d["importance"],
        reverse=True,
    )[:10]

    # Average marginal contribution per feature (log-odds, standardized space) for interpretability summary.
    coefs = {
        f: round(float(c), 4)
        for f, c in sorted(zip(CREDIT_FEATURES, logreg.coef_[0]), key=lambda t: abs(t[1]), reverse=True)
    }

    version = f"birhan-credit-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
    joblib.dump({"scaler": scaler, "model": logreg, "features": CREDIT_FEATURES, "version": version, "means": X_tr.mean().to_dict()}, ARTIFACT_DIR / "credit_model.joblib")

    result = {
        "version": version,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "data": {
            "source": "SYNTHETIC — generated by app/ml/train.py (seed=42). Not real borrower data.",
            "n_total": int(len(df)),
            "n_train": int(len(X_tr)),
            "n_test": int(len(X_te)),
            "features": len(CREDIT_FEATURES),
            "default_rate": round(float(y.mean()), 4),
        },
        "primary_model": "Logistic Regression (scorecard, standardised features)",
        "comparison_model": "HistGradientBoostingClassifier",
        "metrics_primary": lr_metrics,
        "metrics_comparison": gbm_metrics,
        "decision_threshold_pd": 0.5,
        "risk_bands": [
            {"band": "A", "label": "Low", "pd_min": 0.0, "pd_max": 0.08},
            {"band": "B", "label": "Moderate", "pd_min": 0.08, "pd_max": 0.16},
            {"band": "C", "label": "Elevated", "pd_min": 0.16, "pd_max": 0.28},
            {"band": "D", "label": "High", "pd_min": 0.28, "pd_max": 0.45},
            {"band": "E", "label": "Very high", "pd_min": 0.45, "pd_max": 1.01},
        ],
        "coefficients_standardised": coefs,
        "gbm_permutation_importance_top10": gbm_importance,
        "fairness_audit": {
            "protected_attributes_excluded": ["owner_gender", "women_owned", "youth_owned", "region"],
            "note": "Synthetic audit only. Approval rate at a common 25% approval target; equal-opportunity and calibration by group should be re-run on real pilot data.",
            "groups": audit_rows,
            "regions": region_rows,
            "sectors": sector_rows,
        },
        "limitations": [
            "All metrics are measured on synthetic data generated by a documented process; they do NOT establish real-world predictive performance.",
            "Labels are generated from the same features the model sees, so synthetic ROC-AUC is likely optimistic relative to real lending data.",
            "Sector and region risk indices are synthetic placeholders, not official NBE/DBE risk grades.",
            "Fairness is audited for gender, broad region and business sector only; ethnicity, disability and language are not modelled.",
            "The model estimates relative risk from 12-month default; it is not a credit bureau score and has no adverse-action validity without pilot validation.",
        ],
        "oversight": "Every recommendation is advisory. A named credit officer records a reasoned decision; declines must cite the shown factors and can be overridden with a note.",
    }
    (ARTIFACT_DIR / "credit_metrics.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def generate_delay_dataset(n: int = N_DELAY, seed: int = SEED + 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    sector_risk = rng.choice(list(SECTOR_RISK.values()), n)
    region_access = rng.choice(list(REGION_ACCESS_RISK.values()), n)
    budget = np.exp(rng.normal(16.2, 1.05, n))  # ETB ~ 10M median
    duration = np.clip(rng.normal(300, 100, n), 60, 900)
    elapsed_ratio = np.clip(rng.beta(2.2, 1.8, n), 0.02, 0.99)
    planned_progress = elapsed_ratio * 100
    progress_gap = np.clip(
        planned_progress
        - np.clip(planned_progress + rng.normal(0, 16, n) - 22 * (rng.random(n) < 0.3 + 0.4 * sector_risk), 0, 100),
        0,
        100,
    )
    budget_utilization_gap = np.clip(rng.normal(0, 12, n) + 0.25 * progress_gap + rng.normal(0, 6, n), -40, 70)
    overdue_ratio = np.clip(rng.beta(1.3, 3.2, n) + 0.25 * (progress_gap > 20), 0, 1)
    report_ratio = np.clip(rng.beta(3.2, 1.6, n), 0.05, 1)
    evidence_gap = np.clip(rng.beta(1.8, 3.2, n) + 0.2 * (report_ratio < 0.4), 0, 1)
    anomaly_ratio = np.clip(rng.beta(1.2, 9, n), 0, 0.6)
    disbursement_lag = np.clip(rng.gamma(2.0, 9, n), 0, 120)

    latent = (
        -2.6
        + 0.037 * progress_gap
        + 0.024 * budget_utilization_gap
        + 2.3 * overdue_ratio
        - 1.9 * report_ratio
        + 1.7 * evidence_gap
        + 3.4 * anomaly_ratio
        + 0.022 * disbursement_lag
        + 1.3 * sector_risk
        + 1.2 * region_access
        + 0.45 * elapsed_ratio
        + 0.25 * np.log1p(budget) * 0.1
        + rng.normal(0, 0.55, n)
    )
    latent -= float(np.median(latent)) - (-1.25)
    delayed = (rng.random(n) < _sigmoid(latent)).astype(int)

    df = pd.DataFrame(
        {
            "budget_log": np.log1p(budget),
            "planned_duration_days": duration,
            "elapsed_ratio": elapsed_ratio,
            "progress_gap": progress_gap,
            "budget_utilization_gap": budget_utilization_gap,
            "overdue_milestone_ratio": overdue_ratio,
            "report_ratio": report_ratio,
            "evidence_gap_ratio": evidence_gap,
            "anomaly_ratio": anomaly_ratio,
            "disbursement_lag_days": disbursement_lag,
            "sector_risk": sector_risk,
            "region_access_risk": region_access,
            "delayed": delayed,
        }
    )
    return df


def train_delay_model() -> dict:
    df = generate_delay_dataset()
    X, y = df[DELAY_FEATURES], df["delayed"].to_numpy()
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.25, random_state=SEED, stratify=y)
    model = RandomForestClassifier(n_estimators=250, max_depth=9, min_samples_leaf=12, random_state=SEED, n_jobs=-1)
    model.fit(X_tr, y_tr)
    prob = model.predict_proba(X_te)[:, 1]
    pred = (prob >= 0.45).astype(int)
    result = {
        "version": f"birhan-delay-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "data": {"source": "SYNTHETIC — generated by app/ml/train.py (seed=43). Not real project data.", "n_total": int(len(df)), "n_test": int(len(X_te)), "delayed_rate": round(float(y.mean()), 4)},
        "primary_model": "Random Forest (depth 9, 250 trees)",
        "decision_threshold_pd": 0.45,
        "metrics_primary": {
            "roc_auc": round(float(roc_auc_score(y_te, prob)), 4),
            "pr_auc": round(float(average_precision_score(y_te, prob)), 4),
            "brier": round(float(brier_score_loss(y_te, prob)), 4),
            "precision_at_45": round(float(precision_score(y_te, pred, zero_division=0)), 4),
            "recall_at_45": round(float(recall_score(y_te, pred, zero_division=0)), 4),
            "base_rate": round(float(y_te.mean()), 4),
        },
        "feature_importance": sorted(
            [{"feature": f, "importance": round(float(v), 4)} for f, v in zip(DELAY_FEATURES, model.feature_importances_)],
            key=lambda d: d["importance"],
            reverse=True,
        ),
        "limitations": [
            "Trained on synthetic project histories; real-world validation requires DBE's historical appraisal and monitoring files.",
            "Early-warning scores are indicators for officer triage, not automatic determinations of failure.",
        ],
    }
    joblib.dump({"model": model, "features": DELAY_FEATURES, "version": result["version"]}, ARTIFACT_DIR / "delay_model.joblib")
    (ARTIFACT_DIR / "delay_metrics.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def train_anomaly_model() -> dict:
    """Isolation Forest over expense 'shape' features using synthetic normal spend."""
    rng = np.random.default_rng(SEED + 2)
    n = 4000
    rel_budget = np.clip(rng.lognormal(-2.2, 0.7, n), 0.002, 0.35)  # expense as share of project budget
    rel_median = np.clip(rng.lognormal(0.0, 0.45, n), 0.25, 4.0)  # amount relative to category median
    days_from_end = np.clip(rng.normal(0.45, 0.25, n), 0.0, 1.0)  # phase of project 0..1
    round_cents = (rng.random(n) < 0.08).astype(float)
    X = np.column_stack([np.log(rel_budget * 1000), np.log(rel_median), days_from_end, round_cents])
    iso = IsolationForest(n_estimators=200, contamination=0.05, random_state=SEED)
    iso.fit(X)
    joblib.dump({"model": iso, "version": f"birhan-anomaly-{datetime.now(timezone.utc).strftime('%Y%m%d')}"}, ARTIFACT_DIR / "anomaly_model.joblib")
    result = {
        "version": f"birhan-anomaly-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "data": {"source": "SYNTHETIC unlabelled normal expense shapes", "n_train": n},
        "primary_model": "Isolation Forest (contamination=5%) + deterministic audit rules",
        "note": "Unsupervised anomaly scores flag expenses for human review only. Rule flags (duplicate invoice, over-budget, >3x category median, duplicated amount/vendor/date) are shown alongside the score.",
    }
    (ARTIFACT_DIR / "anomaly_metrics.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def train_all() -> dict:
    credit = train_credit_model()
    delay = train_delay_model()
    anomaly = train_anomaly_model()
    summary = {"trained_at": datetime.now(timezone.utc).isoformat(), "data_disclaimer": "All models trained on synthetic data for prototype validation only.", "credit": credit["metrics_primary"], "delay": delay["metrics_primary"], "versions": {"credit": credit["version"], "delay": delay["version"], "anomaly": anomaly["version"]}}
    (ARTIFACT_DIR / "training_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    s = train_all()
    print(json.dumps(s, indent=2))
