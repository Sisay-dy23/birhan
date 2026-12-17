from datetime import date, datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import password_problem

# ---------- Auth / users ----------


def _check_password(v: str) -> str:
    problem = password_problem(v)
    if problem:
        raise ValueError(problem)
    return v


class LoginRequest(BaseModel):
    email: str
    password: str


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    phone: str | None = Field(default=None, max_length=32)
    language: str = "en"
    business_name: str | None = Field(default=None, max_length=200)
    sector: str | None = None
    region: str | None = None
    city: str | None = Field(default=None, max_length=120)

    @field_validator("password")
    @classmethod
    def strong_password(cls, v: str) -> str:
        return _check_password(v)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    phone: str | None
    role: str
    organization: str | None
    language: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UserCreateStaff(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    role: str
    organization: str | None = None
    phone: str | None = None

    @field_validator("password")
    @classmethod
    def strong_password(cls, v: str) -> str:
        return _check_password(v)


class UserRoleUpdate(BaseModel):
    role: str | None = None
    is_active: bool | None = None


# ---------- SME ----------


class SMEBase(BaseModel):
    business_name: str = Field(min_length=2, max_length=200)
    sector: str
    sub_sector: str | None = None
    region: str
    city: str
    woreda: str | None = None
    established_year: int = Field(default=2020, ge=1900, le=date.today().year)
    employees: int = Field(default=1, ge=1, le=100000)
    description: str | None = None
    phone: str | None = Field(default=None, max_length=32)
    tin: str | None = Field(default=None, max_length=40)
    license_number: str | None = Field(default=None, max_length=60)
    has_license: bool = False
    formalization: str = "semi_formal"
    fayda_linked: bool = False
    fayda_number: str | None = Field(default=None, max_length=40)
    women_owned: bool = False
    youth_owned: bool = False
    owner_gender: str = "unspecified"
    owner_age: int | None = Field(default=None, ge=14, le=110)
    owner_experience_years: int = Field(default=1, ge=0, le=80)
    collateral_value: float = Field(default=0.0, ge=0)
    existing_debt: float = Field(default=0.0, ge=0)
    existing_monthly_repayment: float = Field(default=0.0, ge=0)
    digital_payments_share: float = 0.0
    mobile_money_months: int = Field(default=0, ge=0, le=720)
    savings_balance: float = Field(default=0.0, ge=0)
    supplier_concentration: float = 0.3
    seasonality_strength: float = 0.2
    data_sharing_scope: dict[str, Any] | None = None

    @field_validator("digital_payments_share", "supplier_concentration", "seasonality_strength")
    @classmethod
    def clamp_unit(cls, v: float) -> float:
        return max(0.0, min(1.0, float(v)))

    @field_validator("formalization")
    @classmethod
    def valid_formalization(cls, v: str) -> str:
        if v not in ("formal", "semi_formal", "informal"):
            raise ValueError("Formalization must be formal, semi_formal or informal.")
        return v


class SMECreate(SMEBase):
    pass


class SMEUpdate(BaseModel):
    business_name: str | None = Field(default=None, min_length=2, max_length=200)
    sector: str | None = None
    sub_sector: str | None = None
    region: str | None = None
    city: str | None = Field(default=None, max_length=120)
    woreda: str | None = None
    established_year: int | None = Field(default=None, ge=1900, le=date.today().year)
    employees: int | None = Field(default=None, ge=1, le=100000)
    description: str | None = None
    phone: str | None = Field(default=None, max_length=32)
    tin: str | None = Field(default=None, max_length=40)
    license_number: str | None = Field(default=None, max_length=60)
    has_license: bool | None = None
    formalization: str | None = None
    fayda_linked: bool | None = None
    fayda_number: str | None = Field(default=None, max_length=40)
    women_owned: bool | None = None
    youth_owned: bool | None = None
    owner_gender: str | None = None
    owner_age: int | None = Field(default=None, ge=14, le=110)
    owner_experience_years: int | None = Field(default=None, ge=0, le=80)
    collateral_value: float | None = Field(default=None, ge=0)
    existing_debt: float | None = Field(default=None, ge=0)
    existing_monthly_repayment: float | None = Field(default=None, ge=0)
    digital_payments_share: float | None = Field(default=None, ge=0, le=1)
    mobile_money_months: int | None = Field(default=None, ge=0, le=720)
    savings_balance: float | None = Field(default=None, ge=0)
    supplier_concentration: float | None = Field(default=None, ge=0, le=1)
    seasonality_strength: float | None = Field(default=None, ge=0, le=1)
    data_sharing_scope: dict[str, Any] | None = None


class VerificationUpdate(BaseModel):
    decision: str  # verified | rejected | pending
    notes: str | None = None


class SMEOut(SMEBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int | None
    verification_status: str
    verification_notes: str | None
    verified_at: datetime | None
    consent_given_at: datetime | None
    created_at: datetime
    owner_name: str | None = None
    owner_email: str | None = None
    has_financials: bool = False
    last_assessment: dict[str, Any] | None = None


class FinancialRecordIn(BaseModel):
    period: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    revenue: float = Field(ge=0, le=1_000_000_000_000)
    operating_expenses: float = Field(ge=0, le=1_000_000_000_000)
    loan_repayments: float = Field(default=0.0, ge=0, le=1_000_000_000_000)
    cash_balance: float = Field(default=0.0, ge=0, le=1_000_000_000_000)
    digital_inflow: float = Field(default=0.0, ge=0, le=1_000_000_000_000)
    source: str = "declared"

    @field_validator("period")
    @classmethod
    def period_not_in_future(cls, v: str) -> str:
        now = datetime.now(timezone.utc)
        if v > f"{now.year:04d}-{now.month:02d}":
            raise ValueError("Financial period cannot be in the future.")
        return v

    @field_validator("source")
    @classmethod
    def valid_source(cls, v: str) -> str:
        if v not in ("declared", "bank_statement", "mobile_money", "assessor"):
            raise ValueError("Unknown financial record source.")
        return v


class FinancialRecordOut(FinancialRecordIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class CashflowAnalysisOut(BaseModel):
    sme_id: int
    months_available: int
    latest_period: str | None
    avg_monthly_revenue: float
    revenue_volatility: float
    avg_net_cashflow: float
    avg_expense_ratio: float
    liquidity_buffer_months: float
    avg_loan_repayment: float
    digital_share: float
    forecast: list[dict[str, Any]]
    sources: list[str]
    quality: dict[str, Any]


# ---------- Credit ----------


class AssessmentRequest(BaseModel):
    requested_amount: float = Field(gt=0, le=1_000_000_000_000)
    tenor_months: int = Field(default=24, ge=3, le=120)
    purpose: str | None = Field(default=None, max_length=200)
    annual_rate: float = Field(default=14.0, ge=0, le=40)


class ReviewRequest(BaseModel):
    decision: str  # approved | declined | referred | conditional
    note: str = Field(min_length=5, max_length=4000)
    final_amount: float | None = Field(default=None, ge=0, le=1_000_000_000_000)
    final_tenor: int | None = Field(default=None, ge=3, le=120)


class HumanReviewRequestIn(BaseModel):
    reason: str = Field(min_length=10, max_length=2000)
    assessment_id: int | None = None
    correction_note: str | None = Field(default=None, max_length=2000)


class IntegrationFaydaCheckIn(BaseModel):
    sme_id: int
    fayda_number: str | None = Field(default=None, max_length=40)


class IntegrationBankSummaryIn(BaseModel):
    sme_id: int
    months: int = Field(default=6, ge=1, le=24)


class AssessmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sme_id: int
    requested_amount: float
    tenor_months: int
    purpose: str | None
    status: str
    pd_score: float
    credit_score: int
    risk_band: str
    risk_label: str
    recommendation: str
    model_version: str
    metrics_snapshot: dict | None
    factors: list | None
    risk_flags: list | None
    data_quality: dict | None
    affordability: dict | None
    cashflow_summary: dict | None
    narrative: str | None
    created_by: int | None
    created_at: datetime
    reviewed_by: int | None
    review_decision: str | None
    review_note: str | None
    reviewed_at: datetime | None
    final_amount: float | None
    final_tenor: int | None
    sme_name: str | None = None


# ---------- Marketplace / applications ----------


class OpportunityIn(BaseModel):
    title: str
    provider: str
    program_type: str
    description: str
    min_amount: float
    max_amount: float
    min_tenor: int = 6
    max_tenor: int = 60
    indicative_rate: float | None = None
    collateral_requirement: str = "standard"
    sectors: list[str] = ["all"]
    regions: list[str] = ["all"]
    min_months_operating: int = 0
    requires_license: bool = False
    target_segments: list[str] = []
    requirements: list[str] = []
    is_active: bool = True


class OpportunityOut(OpportunityIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    match_score: int | None = None
    match_reasons: list[str] | None = None
    gaps: list[str] | None = None


class ApplicationCreate(BaseModel):
    opportunity_id: int
    amount_requested: float = Field(gt=0)
    tenor_months: int = Field(ge=3, le=120)
    purpose: str = Field(min_length=10, max_length=1000)
    run_assessment: bool = True


class ApplicationDecision(BaseModel):
    decision: str  # under_review | info_requested | approved | declined
    note: str = Field(min_length=3, max_length=4000)


class ApplicationEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    from_status: str | None
    to_status: str
    note: str | None
    actor_name: str | None = None
    created_at: datetime


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    ref: str
    sme_id: int
    opportunity_id: int
    amount_requested: float
    tenor_months: int
    purpose: str
    status: str
    assessment_id: int | None
    match_score: int | None
    assigned_officer_id: int | None
    decision_note: str | None
    submitted_at: datetime | None
    decision_at: datetime | None
    created_at: datetime
    updated_at: datetime
    sme_name: str | None = None
    opportunity_title: str | None = None
    opportunity_provider: str | None = None
    events: list[ApplicationEventOut] = []
    assessment_summary: dict[str, Any] | None = None


# ---------- Projects / monitoring ----------


class MilestoneIn(BaseModel):
    title: str
    description: str | None = None
    planned_start: date
    planned_end: date
    planned_budget: float = Field(gt=0)


class ProjectCreate(BaseModel):
    sme_id: int
    application_id: int | None = None
    title: str
    description: str | None = None
    approved_budget: float = Field(gt=0)
    start_date: date
    end_date: date
    milestones: list[MilestoneIn] = []
    monitoring_officer_id: int | None = None


class MilestoneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    seq: int
    title: str
    description: str | None
    planned_start: date
    planned_end: date
    planned_budget: float
    progress_percent: int
    status: str
    verification_status: str
    verified_at: datetime | None
    completed_at: datetime | None
    actual_spend: float = 0.0


class ProgressReportIn(BaseModel):
    milestone_id: int | None = None
    report_date: date
    narrative: str = Field(min_length=10, max_length=4000)
    progress_percent: int = Field(ge=0, le=100)
    reported_spend: float = Field(default=0.0, ge=0, le=1_000_000_000_000)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    certification: bool = True

    @field_validator("report_date")
    @classmethod
    def report_not_future(cls, v: date) -> date:
        from datetime import timedelta

        if v > date.today() + timedelta(days=1):
            raise ValueError("Report date cannot be in the future.")
        return v


class EvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    milestone_id: int | None
    report_id: int | None
    original_name: str
    mime: str
    size: int
    doc_type: str
    captured_at: date | None
    latitude: float | None
    longitude: float | None
    sha256: str
    verification_status: str
    notes: str | None
    created_at: datetime


class ProgressReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    milestone_id: int | None
    submitted_by: int
    report_date: date
    narrative: str
    progress_percent: int
    reported_spend: float
    latitude: float | None
    longitude: float | None
    status: str
    review_note: str | None
    created_at: datetime
    submitter_name: str | None = None
    evidence: list[EvidenceOut] = []


class ExpenseIn(BaseModel):
    milestone_id: int | None = None
    category: str = Field(min_length=2, max_length=60)
    vendor: str = Field(min_length=2, max_length=160)
    description: str | None = None
    amount: float = Field(gt=0, le=1_000_000_000_000)
    expense_date: date
    payment_method: str = "bank_transfer"
    invoice_number: str | None = Field(default=None, max_length=60)


class ExpenseOut(ExpenseIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    anomaly_score: float
    anomaly_flags: list | None
    created_at: datetime


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int | None
    sme_id: int | None
    application_id: int | None
    alert_type: str
    severity: str
    title: str
    message: str
    status: str
    assigned_to: int | None
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    resolution_note: str | None
    metadata_json: dict | None
    created_at: datetime
    project_title: str | None = None
    sme_name: str | None = None
    what_detected: str | None = None
    why_flagged: str | None = None
    supporting_evidence: list[str] = []
    potential_impact: str | None = None
    recommended_action: str | None = None
    not_confirmed_fraud: bool = True


class AlertUpdate(BaseModel):
    action: str  # acknowledge | resolve | dismiss
    note: str | None = None


class RepaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    due_date: date
    amount_due: float
    amount_paid: float
    paid_date: date | None
    status: str


class RepaymentUpdate(BaseModel):
    amount_paid: float = Field(ge=0)
    paid_date: date | None = None


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sme_id: int
    application_id: int | None
    title: str
    description: str | None
    sector: str
    region: str
    approved_budget: float
    disbursed_amount: float
    start_date: date
    end_date: date
    status: str
    delay_risk: float
    risk_level: str
    risk_factors: list | None
    monitoring_officer_id: int | None
    last_monitored_at: datetime | None
    created_at: datetime
    sme_name: str | None = None


class ProjectDetailOut(ProjectOut):
    milestones: list[MilestoneOut] = []
    reports: list[ProgressReportOut] = []
    expenses: list[ExpenseOut] = []
    evidence: list[EvidenceOut] = []
    alerts: list[AlertOut] = []
    repayments: list[RepaymentOut] = []
    progress: dict[str, Any] | None = None


class EvidenceVerify(BaseModel):
    decision: str  # verified | flagged
    notes: str | None = None


class MilestoneVerify(BaseModel):
    decision: str  # verified | returned
    note: str | None = None


# ---------- Dashboard / reports ----------


class DashboardOut(BaseModel):
    role: str
    kpis: dict[str, Any]
    portfolio: dict[str, Any]
    charts: dict[str, Any]
    recent_alerts: list[AlertOut] = []
    pipeline: dict[str, int] = {}


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    actor_id: int | None
    actor_role: str | None
    action: str
    entity_type: str
    entity_id: str | None
    detail: dict | None
    created_at: datetime
    actor_name: str | None = None


# ---------- Privacy, consent & verification ----------


class ConsentGrantIn(BaseModel):
    purpose: str
    institution_id: int | None = None
    categories: list[str] | None = None
    note: str | None = Field(default=None, max_length=500)


class DocumentRequestIn(BaseModel):
    category: str
    period: str | None = Field(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    message: str = Field(min_length=5, max_length=1000)


class FinancialVerificationIn(BaseModel):
    verification_status: str  # verified | document_supported | self_reported | needs_review
    note: str | None = Field(default=None, max_length=1000)
    authorized_source: str | None = Field(default=None, max_length=160)
    authorized_ref: str | None = Field(default=None, max_length=160)


class DocumentReviewIn(BaseModel):
    decision: str  # verified | document_supported | self_reported | needs_review
    note: str | None = Field(default=None, max_length=1000)
    authorized_source: str | None = Field(default=None, max_length=160)
    authorized_ref: str | None = Field(default=None, max_length=160)


class PrivacyRequestIn(BaseModel):
    request_type: str  # correction | erasure | restriction | access | other
    note: str = Field(min_length=5, max_length=1000)
    assessment_id: int | None = None
