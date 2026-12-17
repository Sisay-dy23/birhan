from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.crypto import decrypt_text, encrypt_text
from app.core.database import Base


class EncryptedString(TypeDecorator):
    """Field-level encrypted text. Legacy plaintext values remain readable and
    are encrypted on the next write."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return encrypt_text(value)

    def process_result_value(self, value, dialect):
        return decrypt_text(value)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(160))
    phone: Mapped[str | None] = mapped_column(String(32))
    role: Mapped[str] = mapped_column(String(32), index=True, default="sme")
    organization: Mapped[str | None] = mapped_column(String(160))
    institution_id: Mapped[int | None] = mapped_column(ForeignKey("institutions.id"), nullable=True)
    language: Mapped[str] = mapped_column(String(8), default="en")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    smes: Mapped[list["SME"]] = relationship(back_populates="owner", foreign_keys="SME.user_id")


class SME(Base):
    __tablename__ = "smes"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    business_name: Mapped[str] = mapped_column(String(200))
    sector: Mapped[str] = mapped_column(String(80), index=True)
    sub_sector: Mapped[str | None] = mapped_column(String(120))
    region: Mapped[str] = mapped_column(String(80), index=True)
    city: Mapped[str] = mapped_column(String(120))
    woreda: Mapped[str | None] = mapped_column(String(120))
    established_year: Mapped[int] = mapped_column(Integer, default=2020)
    employees: Mapped[int] = mapped_column(Integer, default=1)
    description: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(EncryptedString(), nullable=True)
    tin: Mapped[str | None] = mapped_column(EncryptedString(), nullable=True)
    license_number: Mapped[str | None] = mapped_column(EncryptedString(), nullable=True)
    has_license: Mapped[bool] = mapped_column(Boolean, default=False)
    formalization: Mapped[str] = mapped_column(String(20), default="semi_formal")  # formal | semi_formal | informal
    fayda_linked: Mapped[bool] = mapped_column(Boolean, default=False)
    fayda_number: Mapped[str | None] = mapped_column(EncryptedString(), nullable=True)
    women_owned: Mapped[bool] = mapped_column(Boolean, default=False)
    youth_owned: Mapped[bool] = mapped_column(Boolean, default=False)
    owner_gender: Mapped[str] = mapped_column(String(16), default="unspecified")
    owner_age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    owner_experience_years: Mapped[int] = mapped_column(Integer, default=1)
    collateral_value: Mapped[float] = mapped_column(Float, default=0.0)
    existing_debt: Mapped[float] = mapped_column(Float, default=0.0)
    existing_monthly_repayment: Mapped[float] = mapped_column(Float, default=0.0)
    digital_payments_share: Mapped[float] = mapped_column(Float, default=0.0)  # 0..1 share of revenue received digitally
    mobile_money_months: Mapped[int] = mapped_column(Integer, default=0)
    savings_balance: Mapped[float] = mapped_column(Float, default=0.0)
    supplier_concentration: Mapped[float] = mapped_column(Float, default=0.3)  # 0..1
    seasonality_strength: Mapped[float] = mapped_column(Float, default=0.2)
    verification_status: Mapped[str] = mapped_column(String(20), default="unverified", index=True)
    verification_notes: Mapped[str | None] = mapped_column(Text)
    verified_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consent_given_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    data_sharing_scope: Mapped[dict | None] = mapped_column(JSON, default=dict)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    owner: Mapped["User | None"] = relationship(back_populates="smes", foreign_keys=[user_id])
    financials: Mapped[list["FinancialRecord"]] = relationship(
        back_populates="sme", cascade="all, delete-orphan", order_by="FinancialRecord.period"
    )
    assessments: Mapped[list["CreditAssessment"]] = relationship(back_populates="sme", cascade="all, delete-orphan")
    applications: Mapped[list["Application"]] = relationship(back_populates="sme")
    projects: Mapped[list["Project"]] = relationship(back_populates="sme")
    documents: Mapped[list["SmeDocument"]] = relationship(foreign_keys="SmeDocument.sme_id", cascade="all, delete-orphan", back_populates="sme", overlaps="documents")
    consent_grants: Mapped[list["ConsentGrant"]] = relationship(foreign_keys="ConsentGrant.sme_id", overlaps="consent_grants")
    document_requests: Mapped[list["DocumentRequest"]] = relationship(foreign_keys="DocumentRequest.sme_id")


class FinancialRecord(Base):
    """Monthly business cash-flow record. `source` records provenance so the
    engine can weight verified data (bank / mobile money) above self-declaration."""

    __tablename__ = "financial_records"
    __table_args__ = (UniqueConstraint("sme_id", "period", "source", name="uq_fin_sme_period_source"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    sme_id: Mapped[int] = mapped_column(ForeignKey("smes.id"), index=True)
    period: Mapped[str] = mapped_column(String(7))  # YYYY-MM
    revenue: Mapped[float] = mapped_column(Float, default=0.0)
    operating_expenses: Mapped[float] = mapped_column(Float, default=0.0)
    loan_repayments: Mapped[float] = mapped_column(Float, default=0.0)
    cash_balance: Mapped[float] = mapped_column(Float, default=0.0)
    digital_inflow: Mapped[float] = mapped_column(Float, default=0.0)
    source: Mapped[str] = mapped_column(String(24), default="declared")
    # Verification outcome for this monthly record. NULL means derived by the
    # verification engine from `source` and supporting documents.
    verification_status: Mapped[str | None] = mapped_column(String(24), nullable=True)
    verification_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    authorized_source: Mapped[str | None] = mapped_column(String(160), nullable=True)
    authorized_ref: Mapped[str | None] = mapped_column(String(160), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    sme: Mapped["SME"] = relationship(back_populates="financials")


class CreditAssessment(Base):
    __tablename__ = "credit_assessments"

    id: Mapped[int] = mapped_column(primary_key=True)
    sme_id: Mapped[int] = mapped_column(ForeignKey("smes.id"), index=True)
    requested_amount: Mapped[float] = mapped_column(Float, default=0.0)
    tenor_months: Mapped[int] = mapped_column(Integer, default=24)
    purpose: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(24), default="pending_review")
    pd_score: Mapped[float] = mapped_column(Float, default=0.0)
    credit_score: Mapped[int] = mapped_column(Integer, default=0)
    risk_band: Mapped[str] = mapped_column(String(2), default="C")
    risk_label: Mapped[str] = mapped_column(String(32), default="Elevated")
    recommendation: Mapped[str] = mapped_column(String(40), default="refer")
    model_version: Mapped[str] = mapped_column(String(40), default="")
    metrics_snapshot: Mapped[dict | None] = mapped_column(JSON)
    factors: Mapped[list | None] = mapped_column(JSON)  # [{feature,label,value,impact,direction}]
    risk_flags: Mapped[list | None] = mapped_column(JSON)
    data_quality: Mapped[dict | None] = mapped_column(JSON)
    affordability: Mapped[dict | None] = mapped_column(JSON)
    cashflow_summary: Mapped[dict | None] = mapped_column(JSON)
    narrative: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    review_decision: Mapped[str | None] = mapped_column(String(24), nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    final_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    final_tenor: Mapped[int | None] = mapped_column(Integer, nullable=True)

    sme: Mapped["SME"] = relationship(back_populates="assessments")


class FundingOpportunity(Base):
    __tablename__ = "funding_opportunities"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    provider: Mapped[str] = mapped_column(String(160))
    program_type: Mapped[str] = mapped_column(String(40))  # term_loan | lease | working_capital | guarantee | matching_grant
    description: Mapped[str] = mapped_column(Text)
    min_amount: Mapped[float] = mapped_column(Float)
    max_amount: Mapped[float] = mapped_column(Float)
    min_tenor: Mapped[int] = mapped_column(Integer, default=6)
    max_tenor: Mapped[int] = mapped_column(Integer, default=60)
    indicative_rate: Mapped[float | None] = mapped_column(Float, nullable=True)  # annual %, indicative
    collateral_requirement: Mapped[str] = mapped_column(String(24), default="standard")  # none | partial | standard
    sectors: Mapped[list] = mapped_column(JSON, default=list)  # ["all"] or sectors
    regions: Mapped[list] = mapped_column(JSON, default=list)
    min_months_operating: Mapped[int] = mapped_column(Integer, default=0)
    requires_license: Mapped[bool] = mapped_column(Boolean, default=False)
    target_segments: Mapped[list] = mapped_column(JSON, default=list)
    requirements: Mapped[list] = mapped_column(JSON, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    applications: Mapped[list["Application"]] = relationship(back_populates="opportunity")


class Application(Base):
    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(primary_key=True)
    ref: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    sme_id: Mapped[int] = mapped_column(ForeignKey("smes.id"), index=True)
    opportunity_id: Mapped[int] = mapped_column(ForeignKey("funding_opportunities.id"), index=True)
    amount_requested: Mapped[float] = mapped_column(Float)
    tenor_months: Mapped[int] = mapped_column(Integer)
    purpose: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), default="submitted", index=True)
    assessment_id: Mapped[int | None] = mapped_column(ForeignKey("credit_assessments.id"), nullable=True)
    match_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    assigned_officer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decision_note: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=utcnow)
    decision_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    sme: Mapped["SME"] = relationship(back_populates="applications")
    opportunity: Mapped["FundingOpportunity"] = relationship(back_populates="applications")
    events: Mapped[list["ApplicationEvent"]] = relationship(
        back_populates="application", cascade="all, delete-orphan", order_by="ApplicationEvent.created_at"
    )
    assessment: Mapped["CreditAssessment | None"] = relationship()


class ApplicationEvent(Base):
    __tablename__ = "application_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id"), index=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    from_status: Mapped[str | None] = mapped_column(String(24), nullable=True)
    to_status: Mapped[str] = mapped_column(String(24))
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    application: Mapped["Application"] = relationship(back_populates="events")


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    sme_id: Mapped[int] = mapped_column(ForeignKey("smes.id"), index=True)
    application_id: Mapped[int | None] = mapped_column(ForeignKey("applications.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    sector: Mapped[str] = mapped_column(String(80), index=True)
    region: Mapped[str] = mapped_column(String(80))
    approved_budget: Mapped[float] = mapped_column(Float)
    disbursed_amount: Mapped[float] = mapped_column(Float, default=0.0)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(24), default="active", index=True)
    delay_risk: Mapped[float] = mapped_column(Float, default=0.0)
    risk_level: Mapped[str] = mapped_column(String(16), default="low")
    risk_factors: Mapped[list | None] = mapped_column(JSON)
    monitoring_officer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    last_monitored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    sme: Mapped["SME"] = relationship(back_populates="projects")
    milestones: Mapped[list["Milestone"]] = relationship(
        back_populates="project", cascade="all, delete-orphan", order_by="Milestone.seq"
    )
    reports: Mapped[list["ProgressReport"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    evidence: Mapped[list["EvidenceFile"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    expenses: Mapped[list["Expense"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    alerts: Mapped[list["Alert"]] = relationship(back_populates="project")
    repayments: Mapped[list["Repayment"]] = relationship(
        back_populates="project", cascade="all, delete-orphan", order_by="Repayment.due_date"
    )


class Milestone(Base):
    __tablename__ = "milestones"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    planned_start: Mapped[date] = mapped_column(Date)
    planned_end: Mapped[date] = mapped_column(Date)
    planned_budget: Mapped[float] = mapped_column(Float)
    progress_percent: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(24), default="pending")
    verification_status: Mapped[str] = mapped_column(String(24), default="unverified")
    verified_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped["Project"] = relationship(back_populates="milestones")


class ProgressReport(Base):
    __tablename__ = "progress_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    milestone_id: Mapped[int | None] = mapped_column(ForeignKey("milestones.id"), nullable=True)
    submitted_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    report_date: Mapped[date] = mapped_column(Date)
    narrative: Mapped[str] = mapped_column(Text)
    progress_percent: Mapped[int] = mapped_column(Integer, default=0)
    reported_spend: Mapped[float] = mapped_column(Float, default=0.0)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="submitted")
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    project: Mapped["Project"] = relationship(back_populates="reports")
    milestone: Mapped["Milestone | None"] = relationship()
    evidence: Mapped[list["EvidenceFile"]] = relationship(back_populates="report")


class EvidenceFile(Base):
    __tablename__ = "evidence_files"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    milestone_id: Mapped[int | None] = mapped_column(ForeignKey("milestones.id"), nullable=True)
    report_id: Mapped[int | None] = mapped_column(ForeignKey("progress_reports.id"), nullable=True)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    stored_name: Mapped[str] = mapped_column(String(160))
    original_name: Mapped[str] = mapped_column(String(255))
    mime: Mapped[str] = mapped_column(String(80))
    size: Mapped[int] = mapped_column(Integer)
    doc_type: Mapped[str] = mapped_column(String(24), default="other")
    captured_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    verification_status: Mapped[str] = mapped_column(String(24), default="pending")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    project: Mapped["Project"] = relationship(back_populates="evidence")
    report: Mapped["ProgressReport | None"] = relationship(back_populates="evidence")


class Expense(Base):
    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    milestone_id: Mapped[int | None] = mapped_column(ForeignKey("milestones.id"), nullable=True)
    category: Mapped[str] = mapped_column(String(60))
    vendor: Mapped[str] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(Text)
    amount: Mapped[float] = mapped_column(Float)
    expense_date: Mapped[date] = mapped_column(Date)
    payment_method: Mapped[str] = mapped_column(String(40), default="bank_transfer")
    invoice_number: Mapped[str | None] = mapped_column(String(60))
    recorded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    anomaly_score: Mapped[float] = mapped_column(Float, default=0.0)
    anomaly_flags: Mapped[list | None] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    project: Mapped["Project"] = relationship(back_populates="expenses")


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id"), nullable=True, index=True)
    sme_id: Mapped[int | None] = mapped_column(ForeignKey("smes.id"), nullable=True)
    application_id: Mapped[int | None] = mapped_column(ForeignKey("applications.id"), nullable=True)
    alert_type: Mapped[str] = mapped_column(String(40))
    severity: Mapped[str] = mapped_column(String(16), default="medium")
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open", index=True)
    assigned_to: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    dedupe_key: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    acknowledged_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    project: Mapped["Project | None"] = relationship(back_populates="alerts")


class Repayment(Base):
    __tablename__ = "repayments"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    due_date: Mapped[date] = mapped_column(Date)
    amount_due: Mapped[float] = mapped_column(Float)
    amount_paid: Mapped[float] = mapped_column(Float, default=0.0)
    paid_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="scheduled")

    project: Mapped["Project"] = relationship(back_populates="repayments")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    actor_role: Mapped[str | None] = mapped_column(String(32), nullable=True)
    action: Mapped[str] = mapped_column(String(80), index=True)
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    detail: Mapped[dict | None] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


# ---------------------------------------------------------------------------
# Privacy, consent, controlled sharing and evidence-based verification
# ---------------------------------------------------------------------------


class Institution(Base):
    """Financing institution / partner that may receive shared SME information."""

    __tablename__ = "institutions"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    kind: Mapped[str] = mapped_column(String(40), default="lender")  # development_bank | commercial_bank | mfi | guarantee_fund | other
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(160), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ConsentGrant(Base):
    """One consent decision by an SME for a purpose, optionally for a specific
    institution. Rows are append-only history; withdrawal sets status/withdrawn_at."""

    __tablename__ = "consent_grants"

    id: Mapped[int] = mapped_column(primary_key=True)
    sme_id: Mapped[int] = mapped_column(ForeignKey("smes.id"), index=True)
    purpose: Mapped[str] = mapped_column(String(48), index=True)
    institution_id: Mapped[int | None] = mapped_column(ForeignKey("institutions.id"), nullable=True, index=True)
    institution_name: Mapped[str | None] = mapped_column(String(160), nullable=True)  # snapshot for history
    categories: Mapped[list | None] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(16), default="granted", index=True)  # granted | withdrawn
    is_optional: Mapped[bool] = mapped_column(Boolean, default=True)
    statement_version: Mapped[str] = mapped_column(String(24), default="2026-12")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    granted_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    withdrawn_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    sme: Mapped["SME"] = relationship(overlaps="consent_grants")
    institution: Mapped["Institution | None"] = relationship()


class DataAccessLog(Base):
    """Audit trail of who accessed, downloaded or received SME information and why."""

    __tablename__ = "data_access_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    sme_id: Mapped[int] = mapped_column(ForeignKey("smes.id"), index=True)
    actor_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    actor_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    actor_role: Mapped[str | None] = mapped_column(String(32), nullable=True)
    actor_organization: Mapped[str | None] = mapped_column(String(160), nullable=True)
    institution_id: Mapped[int | None] = mapped_column(ForeignKey("institutions.id"), nullable=True)
    institution_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    action: Mapped[str] = mapped_column(String(64), index=True)
    resource_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    resource_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    purpose: Mapped[str | None] = mapped_column(String(80), nullable=True)
    detail: Mapped[dict | None] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class SmeDocument(Base):
    """Supporting business document uploaded for verification. Stored encrypted on disk."""

    __tablename__ = "sme_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    sme_id: Mapped[int] = mapped_column(ForeignKey("smes.id"), index=True)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    doc_category: Mapped[str] = mapped_column(String(40), index=True)
    original_name: Mapped[str] = mapped_column(String(255))
    stored_name: Mapped[str] = mapped_column(String(160), unique=True)
    mime: Mapped[str] = mapped_column(String(80))
    size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    period: Mapped[str | None] = mapped_column(String(7), nullable=True)  # YYYY-MM the document relates to
    stated_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    doc_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    issuer_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    source_type: Mapped[str] = mapped_column(String(32), default="uploaded")  # uploaded | officer_recorded
    verification_status: Mapped[str] = mapped_column(String(24), default="self_reported", index=True)
    checks: Mapped[list | None] = mapped_column(JSON, default=list)
    verification_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    authorized_source: Mapped[str | None] = mapped_column(String(160), nullable=True)
    authorized_ref: Mapped[str | None] = mapped_column(String(160), nullable=True)
    request_id: Mapped[int | None] = mapped_column(ForeignKey("document_requests.id"), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    sme: Mapped["SME"] = relationship(back_populates="documents", overlaps="documents")


class DocumentRequest(Base):
    """A credit officer's request to the SME for additional supporting evidence."""

    __tablename__ = "document_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    sme_id: Mapped[int] = mapped_column(ForeignKey("smes.id"), index=True)
    requested_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    category: Mapped[str] = mapped_column(String(40))
    period: Mapped[str | None] = mapped_column(String(7), nullable=True)
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="open", index=True)  # open | fulfilled | cancelled
    fulfilled_document_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

