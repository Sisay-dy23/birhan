"""Demo seed for Birhan — SYNTHETIC DATA ONLY.

Creates demo staff/business accounts, funding opportunities, 60+ synthetic SME
profiles with monthly cash-flow records, credit assessments, applications,
projects with milestones, reports, evidence placeholders, expenses, alerts and
repayment schedules. Every figure is generated; nothing is a real borrower.

Run manually:  python -m app.seed
"""

from __future__ import annotations

import hashlib
import random
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.crypto import encrypt_bytes
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.ml.inference import annuity_installment, run_credit_assessment, score_expense
from app.ml.train import REGIONS, SECTORS, REGION_ACCESS_RISK, SECTOR_RISK
from app.models import (
    Alert,
    Application,
    ApplicationEvent,
    AuditLog,
    ConsentGrant,
    CreditAssessment,
    DataAccessLog,
    DocumentRequest,
    EvidenceFile,
    Expense,
    FinancialRecord,
    FundingOpportunity,
    Institution,
    Milestone,
    ProgressReport,
    Project,
    Repayment,
    SME,
    SmeDocument,
    User,
)
from app.privacy_policy import PURPOSE_MAP, STATEMENT_VERSION
from app.services import build_repayment_schedule, refresh_project_state, upsert_alert

DEMO_PASSWORD = "Birhan@2026"
TODAY = date.today()
UPLOAD_DIR = Path(settings.upload_dir)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
SCOPE = {"credit_assessment": True, "project_monitoring": True, "data_retention_months": 84}


def _months(n: int) -> list[str]:
    out = []
    y, m = TODAY.year, TODAY.month
    for i in range(n, 0, -1):
        mm = m - i
        yy = y + (mm - 1) // 12
        mm2 = (mm - 1) % 12 + 1
        out.append(f"{yy:04d}-{mm2:02d}")
    return out


def _add_financials(db: Session, sme: SME, rng: random.Random, base_rev: float, opex_ratio: float, months: int = 12, growth: float = 0.012, volatility: float = 0.10, seasonality: float = 0.12, existing_repayment: float = 0.0, digital_share: float = 0.0, verified_from: int | None = None, verified_source: str = "bank_statement", cash_start: float | None = None) -> None:
    periods = _months(months)
    cash = cash_start if cash_start is not None else base_rev * (1 - opex_ratio) * 1.4
    for i, period in enumerate(periods):
        month = int(period.split("-")[1])
        seasonal = 1 + seasonality * (1 if month in (10, 11, 12, 1) else -0.6)
        rev = base_rev * ((1 + growth) ** i) * seasonal * (1 + rng.uniform(-volatility, volatility))
        rev = max(rev, 1000.0)
        opex = rev * opex_ratio * (1 + rng.uniform(-0.05, 0.05))
        repay = existing_repayment * (1 + rng.uniform(-0.05, 0.05)) if existing_repayment else 0.0
        net = rev - opex - repay
        cash = max(0.0, cash + net)
        source = "declared"
        if verified_from is not None and i >= months - verified_from:
            source = verified_source
        db.add(
            FinancialRecord(
                sme_id=sme.id,
                period=period,
                revenue=round(rev, 2),
                operating_expenses=round(opex, 2),
                loan_repayments=round(repay, 2),
                cash_balance=round(cash, 2),
                digital_inflow=round(rev * digital_share * rng.uniform(0.85, 1.05), 2) if digital_share else 0.0,
                source=source,
            )
        )


def _svg_bytes(title: str, subtitle: str, color: str = "#0f766e") -> bytes:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="640" height="420" viewBox="0 0 640 420">
<rect width="640" height="420" fill="#f8fafc"/>
<rect x="24" y="24" width="592" height="372" rx="18" fill="#ffffff" stroke="{color}" stroke-width="3"/>
<rect x="24" y="24" width="592" height="72" rx="18" fill="{color}"/>
<text x="52" y="70" font-family="Arial" font-size="24" font-weight="bold" fill="#ffffff">{title}</text>
<text x="52" y="150" font-family="Arial" font-size="18" fill="#0f172a">{subtitle}</text>
<text x="52" y="196" font-family="Arial" font-size="14" fill="#475569">Synthetic demonstration placeholder — not a real receipt or photograph.</text>
<line x1="52" y1="230" x2="588" y2="230" stroke="#cbd5e1" stroke-width="2"/>
<text x="52" y="270" font-family="Arial" font-size="14" fill="#334155">Birhan prototype evidence file</text>
<text x="52" y="300" font-family="Arial" font-size="14" fill="#334155">Generated for DBE KAMA Cohort 1 demonstration</text>
<rect x="470" y="330" width="118" height="36" rx="8" fill="#ccfbf1"/>
<text x="492" y="354" font-family="Arial" font-size="14" fill="#0f766e">DEMO</text>
</svg>""".encode("utf-8")


def _write_evidence(db: Session, project: Project, milestone: Milestone, report: ProgressReport, uploader: User, doc_type: str, title: str, status: str = "pending") -> EvidenceFile:
    data = _svg_bytes(title, f"{project.title} — {milestone.title}")
    stored = f"seed_{uuid.uuid4().hex[:12]}.svg"
    (UPLOAD_DIR / stored).write_bytes(data)
    ev = EvidenceFile(
        project_id=project.id,
        milestone_id=milestone.id,
        report_id=report.id,
        uploaded_by=uploader.id,
        stored_name=stored,
        original_name=f"{doc_type}_{milestone.id}.svg",
        mime="image/svg+xml",
        size=len(data),
        doc_type=doc_type,
        captured_at=report.report_date - timedelta(days=1),
        latitude=8.98 + (milestone.id % 7) * 0.05,
        longitude=38.75 + (milestone.id % 5) * 0.06,
        sha256=hashlib.sha256(data).hexdigest(),
        verification_status=status,
    )
    db.add(ev)
    return ev


def _make_project(db: Session, sme: SME, app_row: Application | None, title: str, description: str, budget: float, start_offset: int, duration: int, rng: random.Random, *, progress_target: float, spend_ratio: float, completed: bool = False, inject_anomalies: bool = False, uploader: User, officer: User, categories: list[str] | None = None, disbursed_ratio: float = 0.7) -> Project:
    start = TODAY - timedelta(days=start_offset)
    end = start + timedelta(days=duration)
    project = Project(
        sme_id=sme.id,
        application_id=app_row.id if app_row else None,
        title=title,
        description=description,
        sector=sme.sector,
        region=sme.region,
        approved_budget=budget,
        disbursed_amount=round(budget * disbursed_ratio, 2),
        start_date=start,
        end_date=end,
        status="completed" if completed else "active",
        monitoring_officer_id=officer.id,
        created_at=datetime.combine(start - timedelta(days=12), datetime.min.time(), tzinfo=timezone.utc),
    )
    db.add(project)
    db.flush()
    n_ms = 4 if duration >= 240 else 3
    weights = [0.20, 0.30, 0.30, 0.20] if n_ms == 4 else [0.25, 0.40, 0.35]
    target_overall = 1.0 if completed else progress_target
    completed_count = int(target_overall * n_ms)
    partial = (target_overall * n_ms) - completed_count
    categories = categories or ["Materials & equipment", "Works & installation", "Logistics", "Professional services"]
    seg = duration // n_ms
    milestones: list[Milestone] = []
    for i in range(n_ms):
        ms_start = start + timedelta(days=seg * i)
        ms_end = start + timedelta(days=seg * (i + 1) - 1) if i < n_ms - 1 else end
        if i < completed_count:
            prog = 100
        elif i == completed_count:
            prog = int(partial * 100)
        else:
            prog = 0
        status = "completed" if prog >= 100 else "in_progress" if prog > 0 else "pending"
        m = Milestone(
            project_id=project.id,
            seq=i + 1,
            title=f"Milestone {i + 1}: {['Mobilisation & procurement', 'Core works', 'Installation & testing', 'Handover & commissioning'][i % 4]}",
            description="Planned deliverable with budget and evidence requirements.",
            planned_start=ms_start,
            planned_end=ms_end,
            planned_budget=round(budget * weights[i], 2),
            progress_percent=prog,
            status=status,
            verification_status="verified" if (prog >= 100 and completed) else "unverified",
            completed_at=datetime.combine(ms_end, datetime.min.time(), tzinfo=timezone.utc) if prog >= 100 else None,
            verified_by=officer.id if (prog >= 100 and completed) else None,
            verified_at=datetime.now(timezone.utc) if (prog >= 100 and completed) else None,
        )
        db.add(m)
        db.flush()
        milestones.append(m)

        if prog > 0:
            rpt_date = min(ms_end, TODAY - timedelta(days=rng.randint(1, 12)))
            report = ProgressReport(
                project_id=project.id,
                milestone_id=m.id,
                submitted_by=uploader.id,
                report_date=rpt_date,
                narrative=f"Synthetic demo report: '{m.title}' is {prog}% complete. Works proceeded per the approved plan; supporting receipts and site photos are attached for officer review.",
                progress_percent=prog,
                reported_spend=round(m.planned_budget * min(1.0, prog / 100 * spend_ratio / max(target_overall, 0.05) * 0.8), 2),
                latitude=8.98 + (m.id % 7) * 0.05,
                longitude=38.75 + (m.id % 5) * 0.06,
                status="accepted" if completed else "submitted",
                created_at=datetime.combine(rpt_date, datetime.min.time(), tzinfo=timezone.utc),
            )
            db.add(report)
            db.flush()
            if prog >= 30:
                ev = _write_evidence(db, project, m, report, uploader, "photo" if i % 2 == 0 else "receipt", f"Site photo — {m.title}", status="verified" if completed else "pending")
                if i % 2 == 1 and prog >= 60:
                    _write_evidence(db, project, m, report, uploader, "receipt", f"Supplier receipt — {m.title}", status="pending")

    # Expenses: total target = budget * spend_ratio, distributed over milestones with progress > 0
    active_ms = [m for m in milestones if m.progress_percent > 0] or milestones[:1]
    target_spend = budget * spend_ratio
    if target_spend > 0 and active_ms:
        remaining = target_spend
        for idx, m in enumerate(active_ms):
            portion = remaining if idx == len(active_ms) - 1 else target_spend / len(active_ms) * rng.uniform(0.8, 1.2)
            portion = min(portion, max(remaining, 0))
            remaining -= portion
            n_exp = 3
            for j in range(n_exp):
                amount = round(portion / n_exp * rng.uniform(0.88, 1.12), -2)
                if amount <= 0:
                    continue
                exp_date = min(TODAY - timedelta(days=2), max(project.start_date, project.start_date + timedelta(days=rng.randint(5, max(6, (project.end_date - project.start_date).days - 5)))))
                cat = categories[j % len(categories)]
                vendor = rng.choice(["Addis Trading PLC", "Sheger Supplies", "Rift Valley Logistics", "Blue Nile Engineering", "Zewditu Trading", "Abay Materials"])
                scored = score_expense(project, amount=amount, category=cat, vendor=vendor, expense_date=exp_date, invoice_number=f"INV-{project.id:03d}-{m.seq}-{j}", milestone_id=m.id)
                exp = Expense(
                    project_id=project.id,
                    milestone_id=m.id,
                    category=cat,
                    vendor=vendor,
                    description=f"Synthetic demo expense for {m.title}",
                    amount=amount,
                    expense_date=exp_date,
                    payment_method=rng.choice(["bank_transfer", "cheque", "mobile_money"]),
                    invoice_number=f"INV-{project.id:03d}-{m.seq}-{j}",
                    recorded_by=uploader.id,
                    anomaly_score=scored["anomaly_score"],
                    anomaly_flags=scored["flags"],
                    created_at=datetime.combine(exp_date, datetime.min.time(), tzinfo=timezone.utc),
                )
                db.add(exp)
                db.flush()
                if scored["flags"]:
                    top = scored["flags"][0]
                    upsert_alert(
                        db,
                        dedupe_key=f"expense:{exp.id}",
                        alert_type="expense_anomaly",
                        severity="high" if top["severity"] == "high" else "medium",
                        title=f"{project.title}: expense flagged ({top['code'].replace('_', ' ')})",
                        message=f"ETB {exp.amount:,.0f} to {exp.vendor} ({exp.category}): " + " ".join(f["message"] for f in scored["flags"]),
                        project_id=project.id,
                        sme_id=sme.id,
                        assigned_to=officer.id,
                        metadata={"expense_id": exp.id, "flags": scored["flags"], "anomaly_score": scored["anomaly_score"]},
                    )

    if inject_anomalies:
        m = active_ms[-1]
        # 1) Suspiciously round, budget-heavy expense
        bad_amount = round(budget * 0.26, -5)
        exp_date = min(TODAY - timedelta(days=1), m.planned_end)
        scored = score_expense(project, amount=bad_amount, category="Works & installation", vendor="Blue Nile Engineering", expense_date=exp_date, invoice_number="INV-DUP-001", milestone_id=m.id)
        exp = Expense(
            project_id=project.id, milestone_id=m.id, category="Works & installation", vendor="Blue Nile Engineering",
            description="Advance payment for works (synthetic anomaly demo)", amount=bad_amount, expense_date=exp_date,
            payment_method="cheque", invoice_number="INV-DUP-001", recorded_by=uploader.id,
            anomaly_score=scored["anomaly_score"], anomaly_flags=scored["flags"],
        )
        db.add(exp)
        db.flush()
        if scored["flags"]:
            upsert_alert(
                db, dedupe_key=f"expense:{exp.id}", alert_type="expense_anomaly", severity="high",
                title=f"{project.title}: expense flagged ({scored['flags'][0]['code'].replace('_', ' ')})",
                message=f"ETB {exp.amount:,.0f} to {exp.vendor}: " + " ".join(f["message"] for f in scored["flags"]),
                project_id=project.id, sme_id=sme.id, assigned_to=officer.id,
                metadata={"expense_id": exp.id, "flags": scored["flags"], "anomaly_score": scored["anomaly_score"]},
            )
        # 2) Duplicate invoice number with a different amount
        scored2 = score_expense(project, amount=round(budget * 0.07, -3), category="Works & installation", vendor="Blue Nile Engineering", expense_date=exp_date, invoice_number="INV-DUP-001", milestone_id=m.id)
        exp2 = Expense(
            project_id=project.id, milestone_id=m.id, category="Works & installation", vendor="Blue Nile Engineering",
            description="Second claim against the same invoice (synthetic duplicate demo)", amount=round(budget * 0.07, -3), expense_date=exp_date,
            payment_method="bank_transfer", invoice_number="INV-DUP-001", recorded_by=uploader.id,
            anomaly_score=scored2["anomaly_score"], anomaly_flags=scored2["flags"],
        )
        db.add(exp2)
        db.flush()
        if scored2["flags"]:
            upsert_alert(
                db, dedupe_key=f"expense:{exp2.id}", alert_type="expense_anomaly", severity="high",
                title=f"{project.title}: expense flagged ({scored2['flags'][0]['code'].replace('_', ' ')})",
                message=f"ETB {exp2.amount:,.0f} to {exp2.vendor}: " + " ".join(f["message"] for f in scored2["flags"]),
                project_id=project.id, sme_id=sme.id, assigned_to=officer.id,
                metadata={"expense_id": exp2.id, "flags": scored2["flags"], "anomaly_score": scored2["anomaly_score"]},
            )

    # Repayment schedule
    tenor = app_row.tenor_months if app_row else 24
    rate = 14.0
    if app_row and app_row.opportunity and app_row.opportunity.indicative_rate is not None:
        rate = app_row.opportunity.indicative_rate
    build_repayment_schedule(db, project, budget, tenor, rate)
    db.flush()
    db.refresh(project)

    # Mark some repayments paid / late
    for r in sorted(project.repayments, key=lambda r: r.due_date):
        if r.due_date < TODAY - timedelta(days=10):
            r.amount_paid = r.amount_due
            r.paid_date = r.due_date + timedelta(days=rng.randint(0, 4))
            r.status = "paid"
        elif r.due_date < TODAY and (inject_anomalies or rng.random() < 0.18):
            r.amount_paid = 0.0
            r.status = "late" if rng.random() < 0.5 else "missed"
        elif r.due_date < TODAY:
            r.amount_paid = r.amount_due
            r.paid_date = r.due_date
            r.status = "paid"

    refresh_project_state(db, project)
    if completed:
        project.status = "completed"
        project.delay_risk = 0.05
        project.risk_level = "low"
    return project


def _assessment_for(db: Session, sme: SME, amount: float, tenor: int, purpose: str, rate: float, creator: User, review: tuple[str, str] | None = None, reviewer: User | None = None) -> CreditAssessment:
    res = run_credit_assessment(sme, amount, tenor, purpose, rate)
    a = CreditAssessment(
        sme_id=sme.id, requested_amount=amount, tenor_months=tenor, purpose=purpose, status="pending_review",
        pd_score=res["pd_score"], credit_score=res["credit_score"], risk_band=res["risk_band"], risk_label=res["risk_label"],
        recommendation=res["recommendation"], model_version=res["model_version"],
        metrics_snapshot={**res["metrics_snapshot"], "all_factors": res["all_factors"]},
        factors=res["factors"], risk_flags=res["risk_flags"], data_quality=res["data_quality"],
        affordability=res["affordability"], cashflow_summary=res["cashflow_summary"], narrative=res["narrative"],
        created_by=creator.id,
    )
    if review:
        a.status = "reviewed"
        a.review_decision = review[0]
        a.review_note = review[1]
        a.reviewed_by = reviewer.id if reviewer else creator.id
        a.reviewed_at = datetime.now(timezone.utc)
        if review[0] in ("approved", "conditional"):
            a.final_amount = amount
            a.final_tenor = tenor
    db.add(a)
    db.flush()
    return a


def _make_application(db: Session, sme: SME, opp: FundingOpportunity, amount: float, tenor: int, purpose: str, status: str, assessment: CreditAssessment | None, actor: User, decision_note: str | None = None, days_ago: int = 8) -> Application:
    submitted = datetime.now(timezone.utc) - timedelta(days=days_ago)
    app_row = Application(
        ref="PENDING", sme_id=sme.id, opportunity_id=opp.id, amount_requested=amount, tenor_months=tenor,
        purpose=purpose, status=status, assessment_id=assessment.id if assessment else None,
        match_score=88, assigned_officer_id=actor.id if status != "submitted" else None,
        submitted_at=submitted, created_at=submitted,
        decision_note=decision_note, decision_at=submitted + timedelta(hours=30) if status in ("approved", "declined") else None,
    )
    db.add(app_row)
    db.flush()
    app_row.ref = f"BRH-{submitted.year}-{app_row.id:04d}"
    db.add(ApplicationEvent(application_id=app_row.id, actor_id=sme.user_id, from_status=None, to_status="submitted", note="Application submitted through the marketplace.", created_at=submitted))
    if status != "submitted":
        db.add(ApplicationEvent(application_id=app_row.id, actor_id=actor.id, from_status="submitted", to_status="under_review", note="Application picked up for review.", created_at=submitted + timedelta(hours=6)))
    if status == "info_requested":
        db.add(ApplicationEvent(application_id=app_row.id, actor_id=actor.id, from_status="under_review", to_status="info_requested", note=decision_note or "Please upload 6 months of mobile-money statements.", created_at=submitted + timedelta(hours=30)))
    elif status in ("approved", "declined"):
        db.add(ApplicationEvent(application_id=app_row.id, actor_id=actor.id, from_status="under_review", to_status=status, note=decision_note or "", created_at=submitted + timedelta(hours=30)))
    return app_row


def seed_all(db: Session) -> None:
    rng = random.Random(2026)

    # ---------------- Users ----------------
    def mk_user(email: str, name: str, role: str, org: str | None = None, phone: str | None = None) -> User:
        u = User(email=email, password_hash=hash_password(DEMO_PASSWORD), full_name=name, role=role, organization=org, phone=phone or "+2519" + str(rng.randint(10000000, 99999999)))
        db.add(u)
        db.flush()
        return u

    admin = mk_user("admin@birhan.et", "Hanna Tesfaye", "admin", "Birhan Programme Office")
    credit = mk_user("credit@birhan.et", "Dawit Bekele", "credit_officer", "Credit Assessment Unit")
    monitoring = mk_user("monitoring@birhan.et", "Mekdes Alemu", "monitoring_officer", "Project Monitoring Unit")
    fi = mk_user("fi@birhan.et", "Yonas Girma", "fi_partner", "Development Bank of Ethiopia — SME Window")
    selam_u = mk_user("selam@birhan.et", "Selam Tadesse", "sme", phone="+251911223344")
    tesfaye_u = mk_user("tesfaye@birhan.et", "Tesfaye Kebede", "sme", phone="+251911556677")
    tigist_u = mk_user("tigist@birhan.et", "Tigist Abera", "sme", phone="+251911889900")

    # ---------------- Opportunities ----------------
    opps_data = [
        dict(title="DBE SME Working Capital Facility", provider="Development Bank of Ethiopia", program_type="working_capital", description="Short-term working capital for stock, inputs and receivables. Assessment may rely on cash-flow and digital payment evidence where audited accounts are unavailable.", min_amount=50_000, max_amount=2_000_000, min_tenor=6, max_tenor=24, indicative_rate=14.0, collateral_requirement="partial", sectors=["all"], regions=["all"], min_months_operating=6, requires_license=False, target_segments=[], requirements=["Business profile (verified)", "3+ months cash-flow records", "6 months operating history", "Consent to data processing"], is_active=True),
        dict(title="DBE Machinery & Equipment Lease", provider="Development Bank of Ethiopia", program_type="lease", description="Asset-backed lease for productive machinery. The financed asset secures the facility; appraisal assumptions are re-checked at disbursement and during implementation.", min_amount=200_000, max_amount=15_000_000, min_tenor=24, max_tenor=60, indicative_rate=15.0, collateral_requirement="partial", sectors=["Agriculture & Agro-processing", "Manufacturing & Textiles", "Construction & Materials", "Transport & Logistics"], regions=["all"], min_months_operating=12, requires_license=True, target_segments=[], requirements=["Valid business licence", "12+ months operating", "Equipment quotation", "Cash-flow records"], is_active=True),
        dict(title="DBE Women & Youth Enterprise Window", provider="Development Bank of Ethiopia", program_type="term_loan", description="Smaller-ticket term loans with reduced collateral requirements for women-owned and youth-owned enterprises, with business development support.", min_amount=25_000, max_amount=500_000, min_tenor=12, max_tenor=36, indicative_rate=12.0, collateral_requirement="partial", sectors=["all"], regions=["all"], min_months_operating=3, requires_license=False, target_segments=["women_owned", "youth_owned"], requirements=["Business profile", "3+ months cash-flow records", "Owner identity (Fayda where available)", "Simple business plan"], is_active=True),
        dict(title="DBE Agri-Value Chain Finance", provider="Development Bank of Ethiopia", program_type="term_loan", description="Financing for agro-processing, aggregation, storage and input supply along priority value chains, with seasonality-aware repayment schedules.", min_amount=100_000, max_amount=5_000_000, min_tenor=12, max_tenor=48, indicative_rate=13.0, collateral_requirement="partial", sectors=["Agriculture & Agro-processing", "Transport & Logistics"], regions=["all"], min_months_operating=12, requires_license=False, target_segments=[], requirements=["12+ months operating", "Cash-flow records (seasonality considered)", "Off-taker or market evidence", "Land/asset documents if available"], is_active=True),
        dict(title="DBE Export & Manufacturing Term Loan", provider="Development Bank of Ethiopia", program_type="term_loan", description="Medium-term investment finance for manufacturing and export-oriented enterprises expanding productive capacity.", min_amount=500_000, max_amount=20_000_000, min_tenor=24, max_tenor=60, indicative_rate=14.0, collateral_requirement="standard", sectors=["Manufacturing & Textiles", "Agriculture & Agro-processing"], regions=["all"], min_months_operating=24, requires_license=True, target_segments=[], requirements=["Valid business licence", "24+ months operating", "Audited or bank-verified financials", "Investment plan and quotations"], is_active=True),
        dict(title="Merchant Digital Working Capital (illustrative partner)", provider="Partner MFI (illustrative)", program_type="working_capital", description="Illustrative partner product for retail and wholesale merchants using mobile-money and digital payment records for rapid cash-flow-based limits. No live integration is claimed.", min_amount=10_000, max_amount=300_000, min_tenor=6, max_tenor=18, indicative_rate=16.0, collateral_requirement="none", sectors=["Retail & Wholesale Trade", "Hospitality & Tourism"], regions=["all"], min_months_operating=6, requires_license=False, target_segments=["women_owned", "youth_owned"], requirements=["6+ months operating", "Digital payment records preferred", "Business profile"], is_active=True),
        dict(title="Partial Credit Guarantee Window (illustrative partner)", provider="Partner Bank (illustrative)", program_type="guarantee", description="Illustrative partial credit guarantee enabling member banks to lend to creditworthy SMEs with limited collateral, based on the Birhan assessment.", min_amount=100_000, max_amount=3_000_000, min_tenor=12, max_tenor=36, indicative_rate=15.5, collateral_requirement="partial", sectors=["all"], regions=["all"], min_months_operating=12, requires_license=True, target_segments=[], requirements=["Valid business licence", "12+ months operating", "Birhan assessment reviewed by a credit officer"], is_active=True),
        dict(title="Startup & Innovation Grant (illustrative partner)", provider="Innovation Fund partner (illustrative)", program_type="matching_grant", description="Illustrative matching grant for youth-led ICT, digital and professional service ventures with early revenue.", min_amount=50_000, max_amount=250_000, min_tenor=6, max_tenor=12, indicative_rate=0.0, collateral_requirement="none", sectors=["ICT & Professional Services"], regions=["all"], min_months_operating=3, requires_license=False, target_segments=["youth_owned"], requirements=["Registered or in registration", "Early revenue evidence", "Project plan"], is_active=True),
    ]
    opps: dict[str, FundingOpportunity] = {}
    for d in opps_data:
        o = FundingOpportunity(**d)
        db.add(o)
        db.flush()
        opps[d["title"]] = o

    # ---------------- Named demo SMEs ----------------
    selam = SME(
        user_id=selam_u.id, business_name="Selam Coffee Roastery & Export", sector="Agriculture & Agro-processing", sub_sector="Coffee roasting and export",
        region="Addis Ababa", city="Addis Ababa", woreda="Bole", established_year=2019, employees=14,
        description="Roasts and packages specialty coffee for domestic cafés and exports to two buyers in the Gulf. Sourcing from cooperatives in Sidama and Oromia.",
        phone=selam_u.phone, tin="0012345678", license_number="AA/BC/0192837", has_license=True, formalization="formal", fayda_linked=True,
        fayda_number="FYD-2026-00091723", women_owned=True, owner_gender="female", owner_age=36, owner_experience_years=9,
        collateral_value=900_000, existing_debt=400_000, existing_monthly_repayment=18_000, digital_payments_share=0.45, mobile_money_months=40,
        savings_balance=620_000, supplier_concentration=0.35, seasonality_strength=0.18, verification_status="verified", verification_notes="Licence, Fayda and TIN checked; site visit completed.",
        verified_by=credit.id, verified_at=datetime.now(timezone.utc) - timedelta(days=40), consent_given_at=datetime.now(timezone.utc) - timedelta(days=45),
        data_sharing_scope=SCOPE, created_by_id=selam_u.id, created_at=datetime.now(timezone.utc) - timedelta(days=45),
    )
    db.add(selam); db.flush()
    _add_financials(db, selam, rng, base_rev=1_450_000, opex_ratio=0.78, months=12, growth=0.016, volatility=0.07, seasonality=0.14, existing_repayment=18_000, digital_share=0.45, verified_from=6, verified_source="bank_statement", cash_start=520_000)

    tesfaye = SME(
        user_id=tesfaye_u.id, business_name="Kebede Metal Works & Fabrication", sector="Manufacturing & Textiles", sub_sector="Sheet-metal fabrication",
        region="Oromia", city="Adama", woreda="Adama Ketema", established_year=2016, employees=22,
        description="Fabricates grain silos, roofing sheets and light structural steel for agro-processors and construction firms in the Rift Valley.",
        phone=tesfaye_u.phone, tin="0023456789", license_number="OR/BC/0044123", has_license=True, formalization="formal", fayda_linked=True,
        owner_gender="male", owner_age=44, owner_experience_years=15, collateral_value=1_100_000, existing_debt=900_000, existing_monthly_repayment=42_000,
        digital_payments_share=0.25, mobile_money_months=24, savings_balance=180_000, supplier_concentration=0.55, seasonality_strength=0.25,
        verification_status="verified", verification_notes="Registered and inspected; bank statements collected for 6 months.", verified_by=credit.id,
        verified_at=datetime.now(timezone.utc) - timedelta(days=50), consent_given_at=datetime.now(timezone.utc) - timedelta(days=55),
        data_sharing_scope=SCOPE, created_by_id=tesfaye_u.id, created_at=datetime.now(timezone.utc) - timedelta(days=55),
    )
    db.add(tesfaye); db.flush()
    _add_financials(db, tesfaye, rng, base_rev=2_050_000, opex_ratio=0.90, months=12, growth=0.004, volatility=0.19, seasonality=0.22, existing_repayment=42_000, digital_share=0.25, verified_from=6, verified_source="bank_statement", cash_start=90_000)

    tigist = SME(
        user_id=tigist_u.id, business_name="Abera Textiles & Tailoring", sector="Manufacturing & Textiles", sub_sector="Garment making and alterations",
        region="Amhara", city="Bahir Dar", woreda="Belay Zeleke", established_year=2021, employees=7,
        description="Produces school uniforms, workwear and traditional dresses for local retailers and institutions.",
        phone=tigist_u.phone, tin="0034567890", has_license=False, license_number=None, formalization="semi_formal", fayda_linked=True,
        fayda_number="FYD-2026-00055210", women_owned=True, owner_gender="female", owner_age=29, owner_experience_years=5,
        collateral_value=150_000, existing_debt=0, existing_monthly_repayment=0, digital_payments_share=0.35, mobile_money_months=30,
        savings_balance=95_000, supplier_concentration=0.4, seasonality_strength=0.35, verification_status="pending",
        verification_notes="Awaiting licence confirmation from the woreda trade office; Fayda verified.", verified_by=None, verified_at=None,
        consent_given_at=datetime.now(timezone.utc) - timedelta(days=18), data_sharing_scope=SCOPE, created_by_id=tigist_u.id,
        created_at=datetime.now(timezone.utc) - timedelta(days=18),
    )
    db.add(tigist); db.flush()
    _add_financials(db, tigist, rng, base_rev=360_000, opex_ratio=0.80, months=9, growth=0.014, volatility=0.12, seasonality=0.30, digital_share=0.35, verified_from=4, verified_source="mobile_money", cash_start=70_000)

    # ---------------- Synthetic SME pool ----------------
    cities_by_region = {
        "Addis Ababa": ["Addis Ababa"], "Oromia": ["Adama", "Bishoftu", "Jimma"], "Amhara": ["Bahir Dar", "Gondar", "Dessie"],
        "Sidama": ["Hawassa"], "South Ethiopia": ["Wolaita Sodo", "Arba Minch"], "Southwest Ethiopia": ["Bonga", "Mizan Teferi"],
        "Tigray": ["Mekelle"], "Somali": ["Jijiga"], "Afar": ["Semera"], "Central Ethiopia": ["Hosaena", "Waliso"],
        "Benishangul-Gumuz": ["Assosa"], "Gambella": ["Gambella"], "Harari": ["Harar"], "Dire Dawa": ["Dire Dawa"],
    }
    region_weights = [0.20, 0.22, 0.13, 0.05, 0.06, 0.04, 0.05, 0.04, 0.03, 0.05, 0.02, 0.02, 0.01, 0.03]
    prefixes = ["Zewditu", "Abyssinia", "Sheger", "Rift Valley", "Blue Nile", "Walia", "Tana", "Awash", "Entoto", "Merkato", "Hawassa", "Alem", "Gibe", "Baro", "Kafa", "Sheba"]
    suffixes = ["Trading", "Agro Processing", "Manufacturing", "Tailors", "Transport", "Mini Market", "Foods", "Engineering", "Printing", "Services", "Café", "Milling"]
    syn_smes: list[SME] = []
    for i in range(64):
        sector = rng.choice(SECTORS)
        region = rng.choices(REGIONS, weights=region_weights, k=1)[0]
        city = rng.choice(cities_by_region[region])
        women = rng.random() < 0.40
        youth = rng.random() < 0.42
        formal = rng.random() < 0.45
        semi = (not formal) and rng.random() < 0.7
        established = rng.randint(2010, 2024)
        employees = max(1, int(rng.lognormvariate(1.9, 0.7)))
        revenue_scale = revenue_scale = min(4_500_000, max(35_000, rng.lognormvariate(11.4, 0.9))) * (0.75 + 0.35 * formal)
        has_license = rng.random() < (0.25 + 0.65 * (1 if formal else 0.35 if semi else 0.0))
        fayda = rng.random() < (0.25 + 0.6 * (1 if formal else 0.35))
        collateral = round(max(0, rng.lognormvariate(11.3, 1.0) * (0.55 + 0.4 * (1 if formal else 0.3))), -3)
        verif = rng.choices(["verified", "pending", "unverified"], weights=[0.45, 0.25, 0.30], k=1)[0]
        sme = SME(
            user_id=None, business_name=f"{rng.choice(prefixes)} {rng.choice(suffixes)} {i + 1}", sector=sector,
            sub_sector=None, region=region, city=city, woreda=None, established_year=established, employees=employees,
            description=f"Synthetic demo enterprise in {sector.lower()} based in {city}. Not a real business.",
            phone=f"+2519{rng.randint(10000000, 99999999)}", tin=f"00{rng.randint(10000000, 99999999)}" if formal else None,
            license_number=f"LIC-{rng.randint(10000, 99999)}" if has_license else None, has_license=has_license,
            formalization="formal" if formal else "semi_formal" if semi else "informal", fayda_linked=fayda,
            women_owned=women, youth_owned=youth, owner_gender="female" if women else ("male" if rng.random() < 0.8 else "unspecified"),
            owner_age=rng.randint(22, 55) if youth else rng.randint(30, 62), owner_experience_years=max(1, min(25, TODAY.year - established)),
            collateral_value=collateral, existing_debt=round(rng.choice([0, 0, rng.lognormvariate(11, 0.8)]), -2) if True else 0,
            existing_monthly_repayment=0, digital_payments_share=round(min(0.9, rng.betavariate(1.6, 3.0) + (0.2 if fayda else 0)), 2),
            mobile_money_months=rng.choice([0, 6, 12, 24, 36, 48]) if fayda else 0, savings_balance=round(rng.lognormvariate(10.8, 0.9), -2),
            supplier_concentration=round(min(0.95, rng.betavariate(2.2, 4.0)), 2), seasonality_strength=round(min(0.9, rng.betavariate(2.0, 4.0) + (0.1 if sector.startswith("Agriculture") else 0)), 2),
            verification_status=verif, verification_notes="Synthetic demo verification status." if verif != "unverified" else None,
            verified_by=credit.id if verif == "verified" else None, verified_at=datetime.now(timezone.utc) - timedelta(days=rng.randint(5, 60)) if verif == "verified" else None,
            consent_given_at=datetime.now(timezone.utc) - timedelta(days=rng.randint(3, 70)),
            data_sharing_scope=SCOPE, created_by_id=admin.id, created_at=datetime.now(timezone.utc) - timedelta(days=rng.randint(3, 75)),
        )
        if sme.existing_debt:
            sme.existing_monthly_repayment = round(sme.existing_debt / rng.randint(10, 22), 2)
        db.add(sme); db.flush()
        months = rng.choice([6, 8, 10, 12, 12, 12])
        _add_financials(
            db, sme, rng, base_rev=revenue_scale, opex_ratio=rng.uniform(0.62, 0.93), months=months,
            growth=rng.uniform(-0.008, 0.02), volatility=rng.uniform(0.05, 0.22), seasonality=sme.seasonality_strength * 0.5,
            existing_repayment=sme.existing_monthly_repayment, digital_share=sme.digital_payments_share,
            verified_from=(3 if rng.random() < 0.35 else None), verified_source=rng.choice(["bank_statement", "mobile_money"]),
            cash_start=revenue_scale * (1 - 0.75) * rng.uniform(0.4, 2.2),
        )
        syn_smes.append(sme)
    db.flush()

    # ---------------- Assessments + Applications + Projects for named SMEs ----------------
    a_selam = _assessment_for(db, selam, 1_200_000, 24, "Coffee roasting line expansion and export working capital", 13.0, credit, review=("approved", "Strong cash-flow, verified bank statements and a clear export contract. Approved at the requested amount with the standard covenant package."), reviewer=credit)
    a_tesfaye = _assessment_for(db, tesfaye, 2_000_000, 36, "CNC plasma cutting and sheet-rolling equipment", 15.0, credit, review=("approved", "Approved on the strength of the equipment lease structure; monitoring plan must track implementation milestones closely given thin liquidity."), reviewer=credit)
    a_tigist = _assessment_for(db, tigist, 280_000, 24, "Industrial sewing machines and working capital for school-uniform season", 12.0, credit)

    app_selam = _make_application(db, selam, opps["DBE Agri-Value Chain Finance"], 1_200_000, 24, "Expand roasting capacity with a second roaster and packaging line; pre-finance export orders.", "approved", a_selam, credit, "Approved by credit committee on 2 of 3 votes; conditions: insurance on the new roaster and monthly reporting.", days_ago=30)
    app_tesfaye = _make_application(db, tesfaye, opps["DBE Machinery & Equipment Lease"], 2_000_000, 36, "Lease of CNC plasma cutting table and sheet-rolling machine to serve agro-processor orders.", "approved", a_tesfaye, credit, "Approved as an equipment lease; first tranche released after supplier quotation verification.", days_ago=150)
    app_tigist = _make_application(db, tigist, opps["DBE Women & Youth Enterprise Window"], 280_000, 24, "Buy ten industrial sewing machines and pre-finance fabric for the school-uniform season.", "under_review", a_tigist, credit, days_ago=4)

    p_selam = _make_project(
        db, selam, app_selam, "Coffee roasting line expansion", "Install a 60 kg/ batch roaster, packaging line and a small quality lab; expand working capital for export orders.",
        1_500_000, start_offset=95, duration=300, rng=rng, progress_target=0.52, spend_ratio=0.47, uploader=selam_u, officer=monitoring,
        categories=["Roasting equipment", "Packaging & materials", "Installation", "Quality lab"],
    )
    p_tesfaye = _make_project(
        db, tesfaye, app_tesfaye, "Sheet-metal fabrication workshop upgrade", "Procure and install a CNC plasma cutting table, sheet roller and dust extraction; extend the workshop bay.",
        3_200_000, start_offset=215, duration=360, rng=rng, progress_target=0.38, spend_ratio=0.72, inject_anomalies=True, uploader=tesfaye_u, officer=monitoring,
        categories=["Machinery", "Civil works", "Works & installation", "Logistics"],
    )
    # A completed project for Selam (past delivery) to show full lifecycle
    app_selam_old = _make_application(db, selam, opps["DBE SME Working Capital Facility"], 450_000, 18, "Working capital for the 2025 export season (completed and repaid).", "approved", a_selam, credit, "Completed pilot cycle.", days_ago=420)
    for r in []:
        pass
    p_selam_old = _make_project(
        db, selam, app_selam_old, "Export packaging upgrade (completed)", "Upgraded packaging and labelling for retail export cartons. Completed on time and fully repaid.",
        600_000, start_offset=420, duration=270, rng=rng, progress_target=1.0, spend_ratio=0.96, completed=True, uploader=selam_u, officer=monitoring,
        categories=["Packaging equipment", "Design & certification", "Works & installation"],
    )
    # mark all repayments paid for completed project
    for r in p_selam_old.repayments:
        r.status = "paid"
        r.amount_paid = r.amount_due
        r.paid_date = r.due_date

    # ---------------- Synthetic assessments, applications, projects ----------------
    active_opps = list(opps.values())
    assessments_by_sme: dict[int, CreditAssessment] = {selam.id: a_selam, tesfaye.id: a_tesfaye, tigist.id: a_tigist}
    for idx, sme in enumerate(syn_smes):
        if idx < 34:  # assess the first 34
            amount = round(min(3_000_000, max(40_000, rng.lognormvariate(11.8, 0.8))), -3)
            tenor = rng.choice([12, 18, 24, 36])
            a = _assessment_for(db, sme, amount, tenor, "Working capital and equipment (synthetic demo)", 14.0, credit)
            assessments_by_sme[sme.id] = a

    weights_by_sector = {
        "Agriculture & Agro-processing": [opps["DBE Agri-Value Chain Finance"], opps["DBE SME Working Capital Facility"], opps["DBE Women & Youth Enterprise Window"]],
        "Manufacturing & Textiles": [opps["DBE Machinery & Equipment Lease"], opps["DBE Export & Manufacturing Term Loan"], opps["DBE SME Working Capital Facility"], opps["DBE Women & Youth Enterprise Window"]],
        "Retail & Wholesale Trade": [opps["DBE SME Working Capital Facility"], opps["Merchant Digital Working Capital (illustrative partner)"], opps["DBE Women & Youth Enterprise Window"]],
        "Construction & Materials": [opps["DBE Machinery & Equipment Lease"], opps["DBE SME Working Capital Facility"], opps["Partial Credit Guarantee Window (illustrative partner)"]],
        "Transport & Logistics": [opps["DBE Machinery & Equipment Lease"], opps["DBE SME Working Capital Facility"]],
        "Hospitality & Tourism": [opps["DBE SME Working Capital Facility"], opps["Merchant Digital Working Capital (illustrative partner)"], opps["DBE Women & Youth Enterprise Window"]],
        "ICT & Professional Services": [opps["Startup & Innovation Grant (illustrative partner)"], opps["DBE SME Working Capital Facility"]],
        "Health & Education Services": [opps["DBE SME Working Capital Facility"], opps["DBE Women & Youth Enterprise Window"]],
    }
    statuses = ["submitted", "under_review", "under_review", "info_requested", "approved", "approved", "declined", "submitted"]
    created_projects = 0
    for idx, sme in enumerate(syn_smes):
        a = assessments_by_sme.get(sme.id)
        if a is None or idx >= 42:
            continue
        if idx % 3 == 0:
            continue
        opp = rng.choice(weights_by_sector.get(sme.sector, active_opps))
        # keep amount/tenor inside the opportunity window
        amt = round(min(opp.max_amount, max(opp.min_amount, a.requested_amount)), -3)
        tenor = min(opp.max_tenor, max(opp.min_tenor, a.tenor_months))
        status = statuses[idx % len(statuses)]
        days_ago = rng.randint(2, 45)
        note = None
        if status == "declined":
            note = "Declined on affordability grounds: indicative DSCR below threshold after existing obligations; resubmission invited with a smaller ticket."
        elif status == "info_requested":
            note = "Please provide 3 months of mobile-money statements and confirm the supplier quotation."
        elif status == "approved":
            note = "Approved following officer review of cash-flow and verification evidence."
        app_row = _make_application(db, sme, opp, amt, tenor, f"Synthetic request: {opp.title.lower()} for {sme.business_name}.", status, a, credit, note, days_ago=days_ago)
        if status == "approved" and created_projects < 7:
            budget = round(amt * rng.uniform(1.0, 1.35), -3)
            start_offset = rng.randint(40, 170)
            duration = rng.choice([180, 240, 300, 360])
            progress = rng.choice([0.2, 0.35, 0.55, 0.7, 0.85])
            spend = progress * rng.uniform(0.75, 1.25)
            _make_project(
                db, sme, app_row, f"{sme.business_name} — {opp.program_type.replace('_', ' ')} project", f"Synthetic demo project financed under {opp.title}.",
                budget, start_offset=start_offset, duration=duration, rng=rng, progress_target=progress, spend_ratio=spend,
                uploader=credit, officer=monitoring, disbursed_ratio=rng.uniform(0.5, 0.9),
            )
            created_projects += 1

    # ---------------- Demo review records ----------------
    # Review a couple of synthetic assessments to show officer action in analytics
    reviewed = 0
    for sme in syn_smes[:12]:
        a = assessments_by_sme.get(sme.id)
        if a and a.status == "pending_review":
            a.status = "reviewed"
            a.review_decision = "approved" if a.recommendation in ("approve", "approve_with_conditions") else ("declined" if a.recommendation == "decline" else "referred")
            a.review_note = "Reviewed against the shown factors and supporting records (synthetic demo)."
            a.reviewed_by = credit.id
            a.reviewed_at = datetime.now(timezone.utc) - timedelta(days=rng.randint(1, 15))
            a.final_amount = a.requested_amount if a.review_decision == "approved" else None
            a.final_tenor = a.tenor_months if a.review_decision == "approved" else None
            reviewed += 1
            if reviewed >= 8:
                break

    # ---------------- Audit trail samples ----------------
    db.add_all([
        AuditLog(actor_id=admin.id, actor_role="admin", action="seed.demo_loaded", entity_type="system", entity_id="seed", detail={"note": "Synthetic demo dataset loaded", "smes": len(syn_smes) + 3}, created_at=datetime.now(timezone.utc) - timedelta(days=2)),
        AuditLog(actor_id=credit.id, actor_role="credit_officer", action="credit.assessed", entity_type="credit_assessment", entity_id=str(a_tigist.id), detail={"sme_id": tigist.id, "via": "demo"}, created_at=datetime.now(timezone.utc) - timedelta(days=4)),
        AuditLog(actor_id=monitoring.id, actor_role="monitoring_officer", action="evidence.verified", entity_type="project", entity_id=str(p_selam.id), detail={"note": "Site photos checked"}, created_at=datetime.now(timezone.utc) - timedelta(days=1)),
    ])

    db.commit()


def _synthetic_pdf(title: str, lines: list[str]) -> bytes:
    """Small valid single-page PDF used ONLY as clearly-labelled synthetic evidence."""
    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    parts = ["BT /F1 16 Tf 40 780 Td (", esc(title), ") Tj ET"]
    y = 748
    for line in lines:
        parts.append(f"BT /F1 11 Tf 40 {y} Td ({esc(line)}) Tj ET")
        y -= 18
    stream = "\n".join(parts).encode("latin-1", "replace")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for i, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_at = len(out)
    out += f"xref\n0 {len(objs) + 1}\n".encode() + b"0000000000 65535 f \n"
    for off in offsets[1:]:
        out += f"{off:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n").encode()
    return bytes(out)


def _seed_doc(db: Session, sme: SME, uploader: User, *, doc_category: str, title: str, period: str | None, stated_amount: float | None, status: str, reviewed_by: User | None = None, note: str | None = None, doc_date_str: str | None = None, days_ago: int = 10, request_id: int | None = None, checks: list | None = None) -> SmeDocument:
    from datetime import date as _date

    data = _synthetic_pdf(
        f"SYNTHETIC DEMO DOCUMENT — {title}",
        [
            f"Business: {sme.business_name}",
            f"Category: {doc_category}",
            f"Period: {period or 'n/a'}",
            "This is a generated demonstration file. It is NOT a real bank statement, receipt or government document.",
            "Birhan prototype — DBE KAMA Cohort 1.",
        ],
    )
    stored = f"doc_seed_{uuid.uuid4().hex[:12]}.pdf"
    (UPLOAD_DIR / stored).write_bytes(encrypt_bytes(data))
    doc = SmeDocument(
        sme_id=sme.id,
        uploaded_by=uploader.id,
        doc_category=doc_category,
        original_name=f"synthetic_{doc_category}_{period or 'demo'}.pdf",
        stored_name=stored,
        mime="application/pdf",
        size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        period=period,
        stated_amount=stated_amount,
        doc_date=_date.fromisoformat(doc_date_str) if doc_date_str else None,
        issuer_name="Synthetic demo issuer (not a real institution)",
        source_type="uploaded",
        verification_status=status,
        checks=checks or [],
        verification_note=note,
        verified_by=reviewed_by.id if reviewed_by else None,
        verified_at=datetime.now(timezone.utc) - timedelta(days=days_ago) if reviewed_by else None,
        request_id=request_id,
        created_at=datetime.now(timezone.utc) - timedelta(days=days_ago + 1),
    )
    db.add(doc)
    db.flush()
    return doc


def seed_privacy_demo(db: Session) -> bool:
    """Idempotently seed institutions, demo consents, encrypted documents and access logs."""
    if db.scalar(select(Institution).limit(1)) is not None:
        return False
    admin = db.scalar(select(User).where(User.email == "admin@birhan.et"))
    credit = db.scalar(select(User).where(User.email == "credit@birhan.et"))
    monitoring = db.scalar(select(User).where(User.email == "monitoring@birhan.et"))
    fi = db.scalar(select(User).where(User.email == "fi@birhan.et"))
    selam_u = db.scalar(select(User).where(User.email == "selam@birhan.et"))
    tesfaye_u = db.scalar(select(User).where(User.email == "tesfaye@birhan.et"))
    tigist_u = db.scalar(select(User).where(User.email == "tigist@birhan.et"))
    if admin is None or credit is None or selam_u is None:
        return False

    dbe = Institution(name="Development Bank of Ethiopia", kind="development_bank", description="National development bank; reviews SME credit assessments and monitors financed projects.", contact_email="sme-window@dbe.example", is_active=True)
    pbank = Institution(name="Partner Bank (illustrative)", kind="commercial_bank", description="Illustrative partner commercial bank in the Birhan prototype. No live data connection.", is_active=True)
    pmfi = Institution(name="Partner MFI (illustrative)", kind="mfi", description="Illustrative microfinance partner for digital-merchant working capital. No live data connection.", is_active=True)
    db.add_all([dbe, pbank, pmfi])
    db.flush()
    if fi is not None and fi.institution_id is None:
        fi.institution_id = dbe.id
    for u in (credit, monitoring, admin):
        if u is not None and u.institution_id is None:
            u.institution_id = dbe.id

    smes = db.scalars(select(SME)).all()
    for s in smes:
        has_core = db.scalar(select(ConsentGrant).where(ConsentGrant.sme_id == s.id, ConsentGrant.purpose == "credit_assessment"))
        if has_core is None:
            for key in ("credit_assessment", "project_monitoring"):
                p = PURPOSE_MAP[key]
                db.add(ConsentGrant(sme_id=s.id, purpose=key, categories=list(p["categories"]), status="granted", is_optional=False, statement_version=STATEMENT_VERSION, granted_by_id=s.user_id or admin.id, granted_at=(s.consent_given_at or datetime.now(timezone.utc))))

    by_name = {s.business_name: s for s in smes}
    selam = by_name.get("Selam Coffee Roastery & Export")
    tesfaye = by_name.get("Kebede Metal Works & Fabrication")
    tigist = by_name.get("Abera Textiles & Tailoring")
    now = datetime.now(timezone.utc)

    def grant(sme: SME, purpose: str, inst: Institution | None, categories: list[str], *, status: str = "granted", days_ago: int = 5, withdrawn_days_ago: int | None = None, note: str | None = None) -> ConsentGrant:
        g = ConsentGrant(
            sme_id=sme.id,
            purpose=purpose,
            institution_id=inst.id if inst else None,
            institution_name=inst.name if inst else None,
            categories=categories,
            status=status,
            is_optional=True,
            statement_version=STATEMENT_VERSION,
            note=note,
            granted_by_id=sme.user_id or admin.id,
            granted_at=now - timedelta(days=days_ago),
            withdrawn_at=now - timedelta(days=withdrawn_days_ago) if withdrawn_days_ago is not None else None,
            withdrawn_by_id=(sme.user_id or admin.id) if status == "withdrawn" else None,
        )
        db.add(g)
        db.flush()
        return g

    if selam is not None:
        grant(selam, "share_with_institution", dbe, ["business_profile", "financial_records", "bank_statements", "sales_receipts_invoices", "business_licence", "tax_documents"], days_ago=6, note="For the DBE Agri-Value Chain Finance application.")
        grant(selam, "share_with_institution", pbank, ["business_profile", "financial_records", "sales_receipts_invoices"], days_ago=4, note="Working-capital application.")
        grant(selam, "share_with_institution", pmfi, ["business_profile", "financial_records"], status="withdrawn", days_ago=20, withdrawn_days_ago=9, note="Withdrawn after choosing a different product.")
        grant(selam, "tax_document_use", None, ["tax_documents"], days_ago=7, note="Optional use of a voluntarily uploaded TIN certificate as supporting evidence.")
        grant(selam, "identity_verification", None, ["identity_fayda"], days_ago=7, note="Fayda check requested; no live Fayda connection exists in this prototype.")
    if tesfaye is not None:
        grant(tesfaye, "share_with_institution", dbe, ["business_profile", "financial_records", "bank_statements"], days_ago=12)
    if tigist is not None:
        grant(tigist, "share_with_institution", dbe, ["business_profile", "financial_records", "mobile_money_records"], days_ago=3)

    # Documents for the named demo SMEs (synthetic, clearly labelled, encrypted at rest).
    if selam is not None:
        recs = sorted([r for r in selam.financials if r.source == "bank_statement"], key=lambda r: r.period)
        for r in recs[-3:]:
            _seed_doc(
                db, selam, selam_u or admin, doc_category="bank_statement", title="Bank statement summary", period=r.period,
                stated_amount=round(r.revenue, 0), status="document_supported", reviewed_by=credit,
                note="Received and reviewed against declared revenue. Not independently confirmed by the bank (no live bank integration).",
                doc_date_str=f"{r.period}-28", days_ago=6,
            )
        _seed_doc(
            db, selam, selam_u or admin, doc_category="registration_document", title="TIN certificate", period=None,
            stated_amount=None, status="document_supported", reviewed_by=credit,
            note="Reviewed as supporting identity evidence. Birhan does not file this with tax authorities.", doc_date_str="2024-03-12", days_ago=15,
        )
        _seed_doc(
            db, selam, selam_u or admin, doc_category="business_licence", title="Business licence", period=None,
            stated_amount=None, status="document_supported", reviewed_by=credit, note="Licence number matched the profile record.", doc_date_str="2023-01-15", days_ago=16,
        )
    if tesfaye is not None:
        recs = sorted([r for r in tesfaye.financials if r.source == "bank_statement"], key=lambda r: r.period)
        if recs:
            _seed_doc(
                db, tesfaye, tesfaye_u or admin, doc_category="bank_statement", title="Bank statement summary", period=recs[-1].period,
                stated_amount=round(recs[-1].revenue * 0.6, 0), status="needs_review", reviewed_by=credit,
                note="Stated statement total is materially lower than declared revenue; officer to ask for the full statement.",
                doc_date_str=f"{recs[-1].period}-27", days_ago=4,
                checks=[{"code": "statement_amount_mismatch", "severity": "high", "message": "Bank statement total differs from declared revenue by more than 20%."}],
            )
        _seed_doc(
            db, tesfaye, tesfaye_u or admin, doc_category="expense_record", title="Supplier invoice — untouched steel sheets", period=None,
            stated_amount=412_500, status="self_reported", note=None, doc_date_str="2026-01-18", days_ago=3,
        )
    if tigist is not None:
        recs = sorted([r for r in tigist.financials if r.source == "mobile_money"], key=lambda r: r.period)
        req = DocumentRequest(
            sme_id=tigist.id, requested_by=credit.id, category="mobile_money_statement",
            period=recs[-1].period if recs else None,
            message="Please upload the latest 3 months of mobile-money statements to support your declared sales.",
            status="open", created_at=now - timedelta(days=2),
        )
        db.add(req)
        db.flush()
        for r in recs[-2:]:
            _seed_doc(
                db, tigist, tigist_u or admin, doc_category="mobile_money_statement", title="Mobile-money summary", period=r.period,
                stated_amount=round(r.revenue, 0), status="document_supported", reviewed_by=credit,
                note="Reviewed against declared revenue; not independently confirmed by the mobile-money provider.",
                doc_date_str=f"{r.period}-28", days_ago=5,
            )
        _seed_doc(
            db, tigist, tigist_u or admin, doc_category="sales_receipt", title="School-uniform bulk sales receipt", period=None,
            stated_amount=68_000, status="self_reported", note=None, doc_date_str=f"{recs[-1].period}-12" if recs else None, days_ago=1,
        )

    # Access / sharing audit trail samples for Selam.
    if selam is not None:
        def alog(actor: User, action: str, purpose: str, inst: Institution | None, *, resource_type: str, resource_id: str | None = None, days_ago: int = 1, detail: dict | None = None) -> None:
            db.add(
                DataAccessLog(
                    sme_id=selam.id, actor_id=actor.id, actor_name=actor.full_name, actor_role=actor.role,
                    actor_organization=actor.organization, institution_id=inst.id if inst else None,
                    institution_name=inst.name if inst else actor.organization, action=action, resource_type=resource_type,
                    resource_id=resource_id, purpose=purpose, detail=detail or {},
                    created_at=now - timedelta(days=days_ago, hours=3),
                )
            )

        alog(fi, "consent.granted", "share_with_institution", dbe, resource_type="consent", days_ago=6, detail={"categories": ["business_profile", "financial_records", "bank_statements"], "statement_version": STATEMENT_VERSION})
        alog(credit, "profile.viewed", "credit_assessment", dbe, resource_type="profile", days_ago=5)
        alog(credit, "financials.viewed", "credit_assessment", dbe, resource_type="financial_records", days_ago=5, detail={"months": len(selam.financials)})
        alog(credit, "document.downloaded", "evidence_review", dbe, resource_type="document", resource_id="1", days_ago=4, detail={"doc_category": "bank_statement", "role": "credit_officer"})
        alog(credit, "credit.assessment_run", "credit_assessment", dbe, resource_type="credit_assessment", days_ago=4, detail={"requested_amount": 1_200_000})
        alog(fi, "profile.viewed", "financing_partner", dbe, resource_type="profile", days_ago=2, detail={"role": "fi_partner", "note": "Viewed under explicit sharing consent."})
        alog(fi, "financials.viewed", "financing_partner", dbe, resource_type="financial_records", days_ago=2, detail={"role": "fi_partner"})

    db.commit()
    return True


def seed_if_empty() -> bool:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.scalar(select(User).limit(1)) is not None:
            seed_privacy_demo(db)
            return False
        seed_all(db)
        seed_privacy_demo(db)
        return True
    finally:
        db.close()


if __name__ == "__main__":
    created = seed_if_empty()
    print("Seeded demo data." if created else "Database already has users; seed skipped.")
