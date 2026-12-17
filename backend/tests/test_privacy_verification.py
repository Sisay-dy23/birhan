"""Tests for SME privacy/consent, institution-scoped sharing and evidence verification."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.database import engine
from app.main import app

DEMO_PASSWORD = "Birhan@2026"
PDF = b"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\ntrailer << /Root 1 0 R >>\n%%EOF\n"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def login(client: TestClient, email: str, password: str = DEMO_PASSWORD) -> dict[str, str]:
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def new_sme(client: TestClient, with_consent: bool = True) -> tuple[dict[str, str], int, str]:
    suffix = uuid.uuid4().hex[:8]
    email = f"privacy_{suffix}@test.et"
    password = "Password@123"
    r = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": "Privacy Test Owner",
            "business_name": f"Privacy Enterprise {suffix}",
            "sector": "Retail & Wholesale Trade",
            "region": "Addis Ababa",
            "city": "Addis Ababa",
        },
    )
    assert r.status_code == 201, r.text
    headers = login(client, email, password)
    smes = client.get("/api/smes", headers=headers).json()
    assert len(smes) == 1
    return headers, smes[0]["id"], email


def upload_pdf(client: TestClient, headers: dict[str, str], sme_id: int, **data):
    fields = {"doc_category": "bank_statement", **{k: str(v) for k, v in data.items() if v is not None}}
    return client.post(
        f"/api/smes/{sme_id}/documents",
        headers=headers,
        data=fields,
        files={"file": ("statement.pdf", PDF, "application/pdf")},
    )


def test_privacy_catalog_is_public_and_transparent(client: TestClient):
    r = client.get("/api/privacy/catalog")
    assert r.status_code == 200
    body = r.json()
    keys = {c["key"] for c in body["categories"]}
    assert {"business_profile", "financial_records", "tax_documents", "bank_statements", "ownership_inclusion"} <= keys
    assert all(c.get("why") for c in body["categories"])
    assert all("required" in c for c in body["categories"])
    assert any(c["key"] == "tax_documents" and c["required"] is False for c in body["categories"])
    notices = body["notices"]
    assert "does not determine" in notices["tax"].lower()
    assert "immune from lawful disclosure" in notices["lawful_disclosure"].lower()
    assert "never sold" in notices["purpose_limitation"].lower()
    purposes = {p["key"]: p for p in body["purposes"]}
    assert purposes["share_with_institution"]["requires_institution"] is True
    assert purposes["bank_statement_import"]["availability"] == "integration_not_live"
    assert body["subject_rights"]
    assert "PDPP" in body["framework"] or "Personal Data Protection" in body["framework"]


def test_sme_trust_center_has_sharing_access_log_and_verification(client: TestClient):
    headers = login(client, "selam@birhan.et")
    smes = client.get("/api/smes", headers=headers).json()
    sme_id = smes[0]["id"]
    r = client.get(f"/api/smes/{sme_id}/privacy", headers=headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert any(i["institution_name"] == "Development Bank of Ethiopia" for i in body["active_sharing"])
    assert any(g["status"] == "withdrawn" for g in body["consents"])
    assert body["access_log"], "seed should include access events"
    assert any(e["action"] == "document.downloaded" for e in body["access_log"])
    assert body["verification"]["statuses"]["documents_total"] >= 1
    assert body["verification"]["records"]
    assert body["retention"]["months"] == 84
    # Independent confirmation must not be claimed for statement-derived records without a live source.
    for rec in body["verification"]["records"]:
        if rec["verification_status"] == "verified":
            assert rec["authorized_source"] and rec["authorized_ref"]
    assert "tax" in body["catalog"]["notices"]
    assert "no live bank" in body["verification"]["integration_note"].lower()


def test_consent_grant_withdraw_and_institution_scoping(client: TestClient):
    headers, sme_id, _ = new_sme(client)
    fi = login(client, "fi@birhan.et")
    credit = login(client, "credit@birhan.et")
    institutions = client.get("/api/institutions", headers=headers).json()
    dbe = next(i for i in institutions if i["name"] == "Development Bank of Ethiopia")

    # Core consent exists from registration and cannot be withdrawn.
    consents = client.get(f"/api/smes/{sme_id}/consents", headers=headers).json()
    core = next(c for c in consents if c["purpose"] == "credit_assessment")
    assert core["status"] == "granted" and core["is_optional"] is False
    r = client.post(f"/api/smes/{sme_id}/consents/{core['id']}/withdraw", headers=headers)
    assert r.status_code == 400

    # Partner sees nothing before explicit sharing.
    assert all(s["id"] != sme_id for s in client.get("/api/smes", headers=fi).json())
    assert client.get(f"/api/smes/{sme_id}", headers=fi).status_code == 404
    assert client.get(f"/api/smes/{sme_id}/verification", headers=fi).status_code == 404

    # Sharing requires naming an institution and valid categories.
    r = client.post(f"/api/smes/{sme_id}/consents", headers=headers, json={"purpose": "share_with_institution"})
    assert r.status_code == 400
    r = client.post(
        f"/api/smes/{sme_id}/consents",
        headers=headers,
        json={"purpose": "share_with_institution", "institution_id": dbe["id"], "categories": ["not_a_category"]},
    )
    assert r.status_code == 400

    r = client.post(
        f"/api/smes/{sme_id}/consents",
        headers=headers,
        json={
            "purpose": "share_with_institution",
            "institution_id": dbe["id"],
            "categories": ["business_profile", "financial_records"],
            "note": "For working capital review.",
        },
    )
    assert r.status_code == 201, r.text
    grant = r.json()
    assert grant["institution_name"] == "Development Bank of Ethiopia"
    assert grant["institution_id"] == dbe["id"]

    # Now the partner sees exactly this business, and access is logged for the SME.
    assert any(s["id"] == sme_id for s in client.get("/api/smes", headers=fi).json())
    assert client.get(f"/api/smes/{sme_id}", headers=fi).status_code == 200
    assert client.get(f"/api/smes/{sme_id}/verification", headers=fi).status_code == 200
    log = client.get(f"/api/smes/{sme_id}/access-log", headers=headers).json()
    assert any(e["action"] == "profile.viewed" and e["institution_name"] == "Development Bank of Ethiopia" for e in log)

    # Another SME's owner cannot read this business or log.
    other_headers, _, _ = new_sme(client)
    assert client.get(f"/api/smes/{sme_id}/privacy", headers=other_headers).status_code == 404
    assert client.get(f"/api/smes/{sme_id}/access-log", headers=other_headers).status_code == 404

    # Only the owner (not a credit officer) can withdraw optional consent.
    assert client.post(f"/api/smes/{sme_id}/consents/{grant['id']}/withdraw", headers=credit).status_code == 403
    r = client.post(f"/api/smes/{sme_id}/consents/{grant['id']}/withdraw", headers=headers)
    assert r.status_code == 200 and r.json()["status"] == "withdrawn"
    assert all(s["id"] != sme_id for s in client.get("/api/smes", headers=fi).json())
    assert client.get(f"/api/smes/{sme_id}", headers=fi).status_code == 404
    log = client.get(f"/api/smes/{sme_id}/access-log", headers=headers).json()
    assert any(e["action"] == "consent.withdrawn" for e in log)


def test_document_upload_encryption_checks_and_review_workflow(client: TestClient):
    headers, sme_id, _ = new_sme(client)
    credit = login(client, "credit@birhan.et")

    # Upload a statement: it must be self-reported, never automatically "verified".
    r = upload_pdf(client, headers, sme_id, doc_category="bank_statement", period="2026-01", stated_amount=100000, doc_date="2026-01-31")
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["verification_status"] == "self_reported"
    assert "verified" not in doc["status_label"].lower() or doc["status_label"] == "Self-reported"

    # Stored file on disk is encrypted, not the raw PDF.
    with engine.connect() as conn:
        stored = conn.execute(text("SELECT stored_name FROM sme_documents WHERE id = :i"), {"i": doc["id"]}).scalar()
    from pathlib import Path
    from app.core.config import settings

    raw = (Path(settings.upload_dir) / stored).read_bytes()
    assert raw.startswith(b"BRHENC1") and PDF[:8] not in raw

    # Owner download decrypts to the original bytes and logs a download event.
    r = client.get(f"/api/smes/{sme_id}/documents/{doc['id']}/download", headers=headers)
    assert r.status_code == 200 and r.content == PDF
    log = client.get(f"/api/smes/{sme_id}/access-log", headers=headers).json()
    assert any(e["action"] == "document.downloaded" and e["resource_id"] == str(doc["id"]) for e in log)

    # Duplicate upload is flagged for human review.
    dup = upload_pdf(client, headers, sme_id, doc_category="bank_statement", period="2026-02", stated_amount=100000)
    assert dup.status_code == 201
    assert dup.json()["verification_status"] == "needs_review"
    assert any(c["code"] == "duplicate_document" for c in dup.json()["checks"])

    # Future document date is flagged, not rejected as fraud.
    fut = upload_pdf(client, headers, sme_id, doc_category="sales_receipt", period="2026-03", doc_date="2099-01-01")
    assert fut.status_code == 201
    assert fut.json()["verification_status"] == "needs_review"
    assert any(c["code"] == "future_document_date" for c in fut.json()["checks"])

    # An SME cannot review its own documents.
    assert client.post(f"/api/smes/{sme_id}/documents/{doc['id']}/review", headers=headers, json={"decision": "verified"}).status_code == 403

    # Officer cannot mark "verified" without a real authorised source reference.
    r = client.post(f"/api/smes/{sme_id}/documents/{doc['id']}/review", headers=credit, json={"decision": "verified"})
    assert r.status_code == 400
    r = client.post(
        f"/api/smes/{sme_id}/documents/{doc['id']}/review",
        headers=credit,
        json={"decision": "verified", "authorized_source": "Example Bank", "authorized_ref": "REF-123"},
    )
    assert r.status_code == 200 and r.json()["verification_status"] == "verified"
    assert r.json()["authorized_source"] == "Example Bank"

    # Reviewed documents cannot be deleted by the owner.
    assert client.delete(f"/api/smes/{sme_id}/documents/{doc['id']}", headers=headers).status_code == 409

    # Document-supported review without an independent source is allowed and labelled as such.
    r = client.post(
        f"/api/smes/{sme_id}/documents/{dup.json()['id']}/review",
        headers=credit,
        json={"decision": "document_supported", "note": "Reviewed receipt; not independently confirmed."},
    )
    assert r.status_code == 200 and r.json()["verification_status"] == "document_supported"

    # Verification summary reflects all four statuses as applicable.
    v = client.get(f"/api/smes/{sme_id}/verification", headers=headers).json()
    assert set(v["statuses"]) >= {"verified", "document_supported", "self_reported", "needs_review"}
    assert v["documents"]


def test_financial_record_verification_and_request_workflow(client: TestClient):
    headers, sme_id, _ = new_sme(client)
    credit = login(client, "credit@birhan.et")
    r = client.post(
        f"/api/smes/{sme_id}/financials",
        headers=headers,
        json={"period": "2026-01", "revenue": 250000, "operating_expenses": 150000, "loan_repayments": 0, "cash_balance": 80000, "digital_inflow": 50000, "source": "declared"},
    )
    assert r.status_code == 201, r.text
    rec_id = r.json()["id"]

    v = client.get(f"/api/smes/{sme_id}/verification", headers=headers).json()
    row = next(x for x in v["records"] if x["record_id"] == rec_id)
    assert row["verification_status"] == "self_reported"

    # Verified requires an authorised source + reference.
    r = client.post(f"/api/smes/{sme_id}/financials/{rec_id}/verify", headers=credit, json={"verification_status": "verified"})
    assert r.status_code == 400
    r = client.post(
        f"/api/smes/{sme_id}/financials/{rec_id}/verify",
        headers=credit,
        json={"verification_status": "verified", "authorized_source": "Example Bank", "authorized_ref": "BS-2026-01"},
    )
    assert r.status_code == 200
    row = next(x for x in client.get(f"/api/smes/{sme_id}/verification", headers=headers).json()["records"] if x["record_id"] == rec_id)
    assert row["verification_status"] == "verified" and row["independent_confirmation"] is True

    # Officer requests an additional document; SME sees it, uploads against it, and the request is fulfilled.
    r = client.post(
        f"/api/smes/{sme_id}/document-requests",
        headers=credit,
        json={"category": "sales_receipt", "period": "2026-01", "message": "Please attach the January sales receipts."},
    )
    assert r.status_code == 201, r.text
    req_id = r.json()["id"]
    v = client.get(f"/api/smes/{sme_id}/verification", headers=headers).json()
    assert any(x["id"] == req_id for x in v["open_requests"])
    up = upload_pdf(client, headers, sme_id, doc_category="sales_receipt", period="2026-01", stated_amount=120000, doc_date="2026-01-20", request_id=req_id)
    assert up.status_code == 201, up.text
    assert up.json()["request_id"] == req_id
    v = client.get(f"/api/smes/{sme_id}/verification", headers=headers).json()
    assert all(x["id"] != req_id for x in v["open_requests"])

    # An SME cannot create document requests.
    assert client.post(
        f"/api/smes/{sme_id}/document-requests",
        headers=headers,
        json={"category": "sales_receipt", "message": "self request not allowed"},
    ).status_code == 403

    # Privacy request creates a human-review alert and access-log entry.
    r = client.post(f"/api/smes/{sme_id}/privacy-requests", headers=headers, json={"request_type": "correction", "note": "Please correct my January revenue figure."})
    assert r.status_code == 201
    tc = client.get(f"/api/smes/{sme_id}/privacy", headers=headers).json()
    assert any(p["id"] == r.json()["alert_id"] for p in tc["privacy_requests"])
    log = client.get(f"/api/smes/{sme_id}/access-log", headers=headers).json()
    assert any(e["action"] == "privacy_request.correction" for e in log)


def test_sensitive_fields_encrypted_at_rest(client: TestClient):
    headers, sme_id, _ = new_sme(client)
    r = client.patch(
        f"/api/smes/{sme_id}",
        headers=headers,
        json={"tin": "0099887766", "phone": "+251900000001", "license_number": "AA/LIC/12345"},
    )
    assert r.status_code == 200, r.text
    # API returns decrypted value to the authorised owner.
    assert r.json()["tin"] == "0099887766"
    with engine.connect() as conn:
        row = conn.execute(text("SELECT tin, phone, license_number FROM smes WHERE id = :i"), {"i": sme_id}).fetchone()
    for raw_value in row:
        assert raw_value.startswith("enc:v1:")
        assert "0099887766" not in raw_value and "+251900000001" not in raw_value


def test_admin_system_reports_live_integrations_zero(client: TestClient):
    admin = login(client, "admin@birhan.et")
    r = client.get("/api/integrations/status", headers=admin)
    assert r.status_code == 200 and r.json()["live_integrations"] == 0
    meta = client.get("/api/meta/verification")
    assert meta.status_code == 200
    assert [s["key"] for s in meta.json()["statuses"]] == ["verified", "document_supported", "self_reported", "needs_review"]
    assert "No live bank" in meta.json()["integration_note"]
