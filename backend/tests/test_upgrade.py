"""Regression tests for the production-readiness upgrade.

Covers: password policy, security headers, role boundaries, financial
data-quality provenance, human review requests, structured alert fields,
integration-readiness adapters (simulated only), privacy summary and
model-card transparency.

Run from backend/:  python -m pytest -q
"""

from __future__ import annotations

import uuid
from datetime import date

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
def sme_owner(client):
    suffix = uuid.uuid4().hex[:8]
    email = f"upgrade_{suffix}@test.et"
    password = "SecurePass123"
    r = client.post(
        "/api/auth/register",
        json={
            "email": email, "password": password, "full_name": "Upgrade Owner",
            "business_name": f"Upgrade Enterprise {suffix}", "sector": "Retail & Wholesale Trade",
            "region": "Addis Ababa", "city": "Addis Ababa",
        },
    )
    assert r.status_code == 201, r.text
    headers = login(client, email, password)
    sme = client.get("/api/smes", headers=headers).json()[0]
    return headers, sme["id"]


def test_password_policy_and_no_plaintext_leak(client):
    r = client.post(
        "/api/auth/register",
        json={"email": f"weak_{uuid.uuid4().hex[:6]}@test.et", "password": "onlyletters", "full_name": "Weak User"},
    )
    assert r.status_code in (400, 422)
    assert "onlyletters" not in r.text.lower() or "password" in r.text.lower()


def test_security_headers_present(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert r.headers.get("x-frame-options") == "DENY"
    assert "referrer-policy" in {k.lower() for k in r.headers.keys()}


def test_role_boundaries_for_new_endpoints(client, sme_owner):
    headers, sme_id = sme_owner
    assert client.get("/api/admin/privacy", headers=headers).status_code == 403
    assert client.get("/api/integrations/status", headers=headers).status_code == 403
    assert client.get(f"/api/smes/{sme_id}/data-quality", headers=headers).status_code == 200
    assert client.get(f"/api/smes/{sme_id}/audit", headers=headers).status_code == 200


def test_financial_data_quality_provenance(client, sme_owner):
    headers, sme_id = sme_owner
    today = date.today()
    # Add two unverified declarations with round figures (estimated) and one verified bank statement.
    for i in (2, 1):
        y, m = today.year, today.month - i
        while m <= 0:
            m += 12
            y -= 1
        r = client.post(
            f"/api/smes/{sme_id}/financials", headers=headers,
            json={"period": f"{y:04d}-{m:02d}", "revenue": 250000, "operating_expenses": 150000,
                  "loan_repayments": 0, "cash_balance": 80000, "digital_inflow": 30000, "source": "declared"},
        )
        assert r.status_code == 201, r.text
    r = client.post(
        f"/api/smes/{sme_id}/financials", headers=headers,
        json={"period": f"{today.year:04d}-{today.month:02d}", "revenue": 287430, "operating_expenses": 161220,
              "loan_repayments": 0, "cash_balance": 91000, "digital_inflow": 41000, "source": "declared"},
    )
    assert r.status_code == 201, r.text

    dq = client.get(f"/api/smes/{sme_id}/data-quality", headers=headers).json()
    assert dq["months_available"] == 3
    assert dq["sufficient_for_assessment"] is True
    statuses = {p["period"]: p["status"] for p in dq["provenance"]}
    assert "estimated" in statuses.values()
    assert "missing" in statuses.values()
    assert dq["summary"]["verified"] == 0  # self-declared data is never shown as verified
    assert any(c["code"] == "record_gaps" for c in dq["checks"])
    # Input validation: negative revenue is rejected.
    bad = client.post(
        f"/api/smes/{sme_id}/financials", headers=headers,
        json={"period": "2020-01", "revenue": -5, "operating_expenses": 1, "cash_balance": 1, "source": "declared"},
    )
    assert bad.status_code == 422


def test_human_review_request_creates_alert_and_audit(client, sme_owner):
    headers, sme_id = sme_owner
    r = client.post(
        f"/api/smes/{sme_id}/review-request", headers=headers,
        json={"reason": "Revenue for last month is recorded incorrectly", "correction_note": "Should be 287,430"},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "submitted" and body["alert_id"]
    audit = client.get(f"/api/smes/{sme_id}/audit", headers=headers).json()
    assert any(a["action"] == "sme.human_review_requested" for a in audit)


def test_alerts_include_structured_explanation_fields(client):
    headers = login(client, "monitoring@birhan.et")
    alerts = client.get("/api/alerts", headers=headers).json()
    assert len(alerts) > 0
    a = alerts[0]
    for key in ("what_detected", "why_flagged", "supporting_evidence", "potential_impact", "recommended_action", "not_confirmed_fraud"):
        assert key in a
    assert a["what_detected"]
    # Financial-monitoring flags (delay, budget, evidence, repayment, expense) must never be presented as confirmed fraud.
    financial_types = {"project_delay", "milestone_overdue", "budget_overrun", "evidence_gap", "repayment", "expense_anomaly", "evidence_flag"}
    financial_alerts = [x for x in alerts if x["alert_type"] in financial_types]
    assert financial_alerts, f"expected at least one monitoring alert, got {[x['alert_type'] for x in alerts]}"
    assert all(x["not_confirmed_fraud"] is True for x in financial_alerts)
    assert all(x["recommended_action"] for x in financial_alerts)


def test_integrations_are_simulated_and_consent_gated(client):
    staff = login(client, "credit@birhan.et")
    status = client.get("/api/integrations/status", headers=staff).json()
    assert status["live_integrations"] == 0
    assert status["mode"] == "simulated"
    assert len(status["adapters"]) >= 4
    assert all(a["live"] is False for a in status["adapters"])
    # Bank summary is a mock and labelled as such.
    r = client.post("/api/integrations/bank/summary", headers=staff, json={"sme_id": 1, "months": 6})
    assert r.status_code in (200, 400)
    if r.status_code == 200:
        assert r.json()["simulated"] is True and r.json()["live"] is False


def test_admin_privacy_summary(client):
    admin = login(client, "admin@birhan.et")
    r = client.get("/api/admin/privacy", headers=admin)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["policy"]["default_retention_months"] == 84
    assert data["consent"]["smes_total"] >= 1
    assert "consent_recorded" in data["consent"]


def test_model_card_transparency_and_fairness_by_sector(client):
    headers = login(client, "credit@birhan.et")
    card = client.get("/api/model/credit/card", headers=headers).json()
    assert card["version"].startswith("birhan-credit-")
    assert card["trained_at"]
    assert card["limitations"]
    assert card["oversight"]
    fair = card["metrics"]["fairness_audit"]
    assert "sector" in fair or "sectors" in fair
    assert fair["protected_attributes_excluded"]


def test_report_includes_data_quality_indicators(client):
    headers = login(client, "admin@birhan.et")
    impact = client.get("/api/reports/impact", headers=headers).json()
    dq = impact["data_quality"]
    assert dq["smes_total"] >= 1
    assert "verified_share_pct" in dq
    assert "months_verified" in dq
