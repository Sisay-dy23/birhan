"""API tests for Birhan. Run from backend/:  python -m pytest -q

Tests run against the seeded demonstration database (synthetic data only).
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app

DEMO_PASSWORD = "Birhan@2026"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def login(client: TestClient, email: str, password: str = DEMO_PASSWORD) -> dict[str, str]:
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="module")
def credit_headers(client):
    return login(client, "credit@birhan.et")


@pytest.fixture(scope="module")
def monitoring_headers(client):
    return login(client, "monitoring@birhan.et")


@pytest.fixture(scope="module")
def admin_headers(client):
    return login(client, "admin@birhan.et")


@pytest.fixture(scope="module")
def selam_headers(client):
    return login(client, "selam@birhan.et")


def new_sme_account(client: TestClient) -> tuple[dict[str, str], int]:
    suffix = uuid.uuid4().hex[:8]
    email = f"owner_{suffix}@test.et"
    password = "Password@123"
    r = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": "Test Owner",
            "business_name": f"Test Enterprise {suffix}",
            "sector": "Retail & Wholesale Trade",
            "region": "Addis Ababa",
            "city": "Addis Ababa",
        },
    )
    assert r.status_code == 201, r.text
    headers = login(client, email, password)
    smes = client.get("/api/smes", headers=headers).json()
    assert len(smes) == 1
    return headers, smes[0]["id"]


def add_financials(client: TestClient, headers: dict[str, str], sme_id: int, months: int = 6):
    today = date.today()
    for i in range(months, 0, -1):
        y, m = today.year, today.month - i
        while m <= 0:
            m += 12
            y -= 1
        r = client.post(
            f"/api/smes/{sme_id}/financials",
            headers=headers,
            json={
                "period": f"{y:04d}-{m:02d}",
                "revenue": 240000 + i * 2500,
                "operating_expenses": 170000,
                "loan_repayments": 0,
                "cash_balance": 90000,
                "digital_inflow": 60000,
                "source": "declared",
            },
        )
        assert r.status_code == 201, r.text


# ---------------------------------------------------------------------------


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_authentication_required(client):
    assert client.get("/api/smes").status_code == 401
    assert client.get("/api/dashboard").status_code == 401
    assert client.post("/api/auth/login", json={"email": "nobody@birhan.et", "password": "wrong"}).status_code == 401


def test_role_based_access(client, selam_headers, credit_headers, admin_headers):
    # SMEs cannot access staff/admin endpoints.
    assert client.get("/api/admin/users", headers=selam_headers).status_code == 403
    assert client.get("/api/reports/export/smes", headers=selam_headers).status_code == 403
    assert client.get("/api/admin/users", headers=credit_headers).status_code == 403
    # Admin can.
    assert client.get("/api/admin/users", headers=admin_headers).status_code == 200
    assert client.get("/api/admin/audit", headers=admin_headers).status_code == 200
    assert client.get("/api/reports/export/smes", headers=admin_headers).status_code == 200


def test_sme_cannot_view_other_sme(client, selam_headers):
    tesfaye = login(client, "tesfaye@birhan.et")
    # Selam's business id is found via her list.
    selam_sme = client.get("/api/smes", headers=selam_headers).json()[0]
    r = client.get(f"/api/smes/{selam_sme['id']}", headers=tesfaye)
    assert r.status_code == 404
    other_projects = client.get("/api/projects", headers=tesfaye).json()
    if other_projects:
        assert client.get(f"/api/projects/{other_projects[0]['id']}", headers=selam_headers).status_code in (200, 404)


def test_staff_assessment_and_review(client, credit_headers):
    sme = client.get("/api/smes", headers=credit_headers).json()[0]
    r = client.post(
        f"/api/smes/{sme['id']}/assessments",
        headers=credit_headers,
        json={"requested_amount": 400000, "tenor_months": 24, "purpose": "Working capital", "annual_rate": 14},
    )
    assert r.status_code == 201, r.text
    a = r.json()
    assert 300 <= a["credit_score"] <= 850
    assert a["factors"], "explainability factors must be present"
    assert a["affordability"]["monthly_instalment"] > 0
    assert a["metrics_snapshot"]["trained_on"] == "synthetic"

    # SME cannot review; credit officer can.
    selam_headers = login(client, "selam@birhan.et")
    assert client.post(f"/api/assessments/{a['id']}/review", headers=selam_headers, json={"decision": "approved", "note": "Self approval attempt"}).status_code == 403
    r = client.post(f"/api/assessments/{a['id']}/review", headers=credit_headers, json={"decision": "approved", "note": "Reviewed against affordability and cash-flow evidence."})
    assert r.status_code == 200
    assert r.json()["status"] == "reviewed"
    assert r.json()["review_decision"] == "approved"


def test_new_sme_end_to_end_application(client, credit_headers):
    headers, sme_id = new_sme_account(client)
    # Too few records -> cannot assess.
    r = client.post(f"/api/smes/{sme_id}/assessments", headers=headers, json={"requested_amount": 200000, "tenor_months": 24})
    assert r.status_code == 400

    add_financials(client, headers, sme_id)
    cf = client.get(f"/api/smes/{sme_id}/cashflow", headers=headers)
    assert cf.status_code == 200 and cf.json()["months_available"] == 6

    # Consent then assessment.
    r = client.post(f"/api/smes/{sme_id}/consent", headers=headers, json={"credit_assessment": True, "project_monitoring": True, "data_retention_months": 84})
    assert r.status_code == 200 and r.json()["consent_given_at"]

    r = client.post(f"/api/smes/{sme_id}/assessments", headers=headers, json={"requested_amount": 250000, "tenor_months": 24, "purpose": "Stock purchase", "annual_rate": 14})
    assert r.status_code == 201
    assert r.json()["credit_score"] > 0

    opps = client.get(f"/api/opportunities?for_sme={sme_id}", headers=headers)
    assert opps.status_code == 200
    eligible = [o for o in opps.json() if o["match_score"] is not None]
    assert eligible, "matching should score opportunities"
    assert eligible[0]["match_score"] >= eligible[-1]["match_score"]

    # Choose an opportunity without gaps within amount range.
    target = next((o for o in eligible if not o["gaps"]), None)
    if target is None:
        pytest.skip("No fully eligible opportunity for synthetic test SME parameters")
    amount = min(target["max_amount"], max(target["min_amount"], 250000))
    tenor = min(target["max_tenor"], max(target["min_tenor"], 24))
    r = client.post(
        "/api/applications",
        headers=headers,
        json={"opportunity_id": target["id"], "amount_requested": amount, "tenor_months": tenor, "purpose": "Stock purchase for the upcoming season", "run_assessment": True},
    )
    assert r.status_code == 201, r.text
    app_row = r.json()
    assert app_row["ref"].startswith("BRH-")
    assert app_row["assessment_id"] is not None

    # Duplicate active application rejected.
    dup = client.post(
        "/api/applications",
        headers=headers,
        json={"opportunity_id": target["id"], "amount_requested": amount, "tenor_months": tenor, "purpose": "Stock purchase for the upcoming season", "run_assessment": False},
    )
    assert dup.status_code == 409

    # Credit officer moves to review then requests info; SME resubmits; officer approves.
    r = client.post(f"/api/applications/{app_row['id']}/decision", headers=credit_headers, json={"decision": "under_review", "note": "Starting review"})
    assert r.status_code == 200
    r = client.post(f"/api/applications/{app_row['id']}/decision", headers=credit_headers, json={"decision": "info_requested", "note": "Please clarify supplier terms"})
    assert r.status_code == 200
    r = client.post(f"/api/applications/{app_row['id']}/resubmit", headers=headers)
    assert r.status_code == 200 and r.json()["status"] == "submitted"
    r = client.post(f"/api/applications/{app_row['id']}/decision", headers=credit_headers, json={"decision": "approved", "note": "Approved after clarification."})
    assert r.status_code == 200 and r.json()["status"] == "approved"


def test_project_report_evidence_and_expense_flow(client, selam_headers, monitoring_headers):
    projects = client.get("/api/projects", headers=selam_headers).json()
    project = next((p for p in projects if p["status"] == "active"), projects[0])
    pid = project["id"]
    detail = client.get(f"/api/projects/{pid}", headers=selam_headers).json()
    milestone = detail["milestones"][0]

    r = client.post(
        f"/api/projects/{pid}/reports",
        headers=selam_headers,
        json={
            "milestone_id": milestone["id"], "report_date": date.today().isoformat(),
            "narrative": "Completed scheduled works and attached supporting receipts for officer review.",
            "progress_percent": 100, "reported_spend": 50000, "latitude": 9.01, "longitude": 38.76, "certification": True,
        },
    )
    assert r.status_code == 201, r.text
    report_id = r.json()["id"]

    # Report without certification rejected.
    bad = client.post(
        f"/api/projects/{pid}/reports",
        headers=selam_headers,
        json={"milestone_id": milestone["id"], "report_date": date.today().isoformat(), "narrative": "Uncertified narrative text", "progress_percent": 50, "certification": False},
    )
    assert bad.status_code in (400, 422)

    content = b"demo receipt content for automated test " + uuid.uuid4().bytes[:8]
    files = {"file": ("receipt.png", content, "image/png")}
    r = client.post(f"/api/projects/{pid}/reports/{report_id}/evidence", headers=selam_headers, files=files, data={"doc_type": "receipt"})
    assert r.status_code == 201, r.text
    assert r.json()["verification_status"] == "pending"
    assert len(r.json()["sha256"]) == 64

    # Uploading the exact same file again is flagged as a duplicate.
    r2 = client.post(f"/api/projects/{pid}/reports/{report_id}/evidence", headers=selam_headers, files={"file": ("receipt_again.png", content, "image/png")}, data={"doc_type": "receipt"})
    assert r2.status_code == 201
    assert r2.json()["verification_status"] == "flagged"

    # Unsupported file type rejected.
    bad_file = client.post(f"/api/projects/{pid}/reports/{report_id}/evidence", headers=selam_headers, files={"file": ("malware.exe", b"MZ", "application/octet-stream")}, data={"doc_type": "other"})
    assert bad_file.status_code == 400

    # Monitoring officer verifies evidence.
    ev_id = r.json()["id"]
    r = client.patch(f"/api/evidence/{ev_id}/verify", headers=monitoring_headers, json={"decision": "verified", "notes": "Receipt matches procurement records."})
    assert r.status_code == 200 and r.json()["verification_status"] == "verified"
    # SME cannot verify evidence.
    assert client.patch(f"/api/evidence/{ev_id}/verify", headers=selam_headers, json={"decision": "verified"}).status_code == 403

    # Duplicate invoice numbers trigger expense anomaly flags and an alert.
    invoice = f"TEST-DUP-{uuid.uuid4().hex[:6]}"
    for amount in (120000, 45000):
        r = client.post(
            f"/api/projects/{pid}/expenses",
            headers=selam_headers,
            json={"milestone_id": milestone["id"], "category": "Works", "vendor": "Test Vendor PLC", "amount": amount, "expense_date": date.today().isoformat(), "payment_method": "bank_transfer", "invoice_number": invoice},
        )
        assert r.status_code == 201, r.text
    flagged = client.get(f"/api/projects/{pid}/expenses", headers=selam_headers)
    # Expense list lives in the project detail.
    expenses = client.get(f"/api/projects/{pid}", headers=selam_headers).json()["expenses"]
    matching = [e for e in expenses if e.get("invoice_number") == invoice]
    assert len(matching) == 2
    assert any(e["anomaly_flags"] for e in matching), "duplicate invoice must raise anomaly flags"

    alerts = client.get(f"/api/alerts?project_id={pid}", headers=monitoring_headers).json()
    assert any(a["alert_type"] == "expense_anomaly" for a in alerts)

    # SME can acknowledge but not resolve alerts.
    alert = next(a for a in alerts if a["status"] == "open")
    assert client.patch(f"/api/alerts/{alert['id']}", headers=selam_headers, json={"action": "resolve", "note": "not allowed"}).status_code == 403
    assert client.patch(f"/api/alerts/{alert['id']}", headers=selam_headers, json={"action": "acknowledge"}).status_code == 200
    assert client.patch(f"/api/alerts/{alert['id']}", headers=monitoring_headers, json={"action": "resolve", "note": "Vendor invoice verified and corrected."}).status_code == 200


def test_project_creation_from_approved_application(client, credit_headers):
    apps = client.get("/api/applications?status=approved", headers=credit_headers).json()
    approved = next((a for a in apps if a["status"] == "approved"), None)
    assert approved is not None
    start = date.today() - timedelta(days=10)
    end = start + timedelta(days=180)
    r = client.post(
        "/api/projects",
        headers=credit_headers,
        json={
            "sme_id": approved["sme_id"], "application_id": approved["id"], "title": f"Test project {uuid.uuid4().hex[:5]}",
            "approved_budget": approved["amount_requested"], "start_date": start.isoformat(), "end_date": end.isoformat(),
            "milestones": [{"title": "Implementation", "planned_start": start.isoformat(), "planned_end": end.isoformat(), "planned_budget": approved["amount_requested"]}],
        },
    )
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["repayments"], "repayment schedule must be generated"
    assert p["status"] == "active"


def test_dashboard_and_impact_reports(client, selam_headers, admin_headers):
    for h in (selam_headers, admin_headers):
        r = client.get("/api/dashboard", headers=h)
        assert r.status_code == 200
        body = r.json()
        assert "kpis" in body and "charts" in body
    r = client.get("/api/reports/impact", headers=admin_headers)
    assert r.status_code == 200
    assert "NOT measured pilot outcomes" in r.json()["disclaimer"]


def test_model_cards_and_exports(client, credit_headers, admin_headers):
    card = client.get("/api/model/credit/card", headers=credit_headers).json()
    assert card["metrics"]["metrics_primary"]["roc_auc"] > 0.5
    assert "synthetic" in card["disclaimer"].lower()
    for dataset in ("smes", "applications", "projects", "assessments"):
        r = client.get(f"/api/reports/export/{dataset}", headers=admin_headers)
        assert r.status_code == 200
        assert "text/csv" in r.headers["content-type"]
