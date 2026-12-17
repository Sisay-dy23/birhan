# Birhan — SME Privacy, Tax Concerns, Data Trust & Evidence-Based Verification

This document describes the privacy, consent, controlled-sharing and verification system added to Birhan in response to two adoption barriers:

1. SME owners fear that sharing financial information could expose them to tax consequences.
2. Financial institutions need to know how reliable each piece of customer-provided information is.

All demonstration data is synthetic. No live bank, mobile-money, tax-authority, credit-bureau or Fayda integration exists; the UI and APIs state this explicitly.

---

## 1. What was added (summary)

| Layer | Addition |
|---|---|
| Database (additive tables) | `institutions`, `consent_grants`, `data_access_logs`, `sme_documents`, `document_requests`; new nullable columns on `users` (`institution_id`) and `financial_records` (`verification_status`, `verification_note`, `verified_by`, `verified_at`, `authorized_source`, `authorized_ref`) |
| Encryption | Field-level Fernet encryption for `smes.phone`, `tin`, `license_number`, `fayda_number` (prefix `enc:v1:`); whole-file encryption for SME documents (`BRHENC1` + Fernet token) |
| Privacy policy content | `backend/app/privacy_policy.py` — categories with reasons and required/optional flags, consent purposes, notices (tax, lawful disclosure, purpose limitation, encryption, compliance), subject rights |
| Verification engine | `backend/app/verification.py` — four statuses, document categories, consistency/duplicate/date/amount/missing-evidence checks, per-record and per-document status derivation |
| APIs | `backend/app/routers/privacy.py`, `backend/app/routers/verification.py`; institution-scoped access in `deps.py` and `smes.py` |
| Frontend | `frontend/src/pages/TrustCenter.tsx` (`/app/trust`) and `frontend/src/pages/Verification.tsx` (`/app/verification`) |
| Tests | `backend/tests/test_privacy_verification.py` (7 tests) alongside the existing 20 |

Existing tables and rows are preserved. Startup migrations are additive and idempotent (`app/core/migrations.py` now checks the SQLAlchemy inspector so SQLite does not silently treat a missing quoted column as a string literal).

---

## 2. Privacy and controlled data sharing

### 2.1 Transparency: what is collected and why

Every data category in the public catalog (`GET /api/privacy/catalog`) states:

- **Label and examples** — what it includes.
- **Why** — the concrete purpose (e.g. monthly financials are used for cash-flow and repayment-capacity analysis).
- **Required vs optional** — core profile and monthly financials are required for the service; business licence, bank statements, mobile-money records, sales receipts, expense records, tax documents, inclusion information and Fayda details are optional.
- **Retention** and **shared-with** statements.

### 2.2 Consent model

- Registration records the two **core** processing consents (`credit_assessment`, `project_monitoring`) in `consent_grants` with `is_optional = false`; these cannot be withdrawn while the account is active.
- **`share_with_institution`** is specific: the SME chooses one exact institution and a subset of categories. Only an active grant for that institution and purpose allows a `fi_partner` user to see the business in `GET /api/smes`, `GET /api/smes/{id}`, assessments, verification, documents or downloads. Access is also limited to the partner's own institution (resolved from `users.institution_id` or organisation name).
- Withdrawal is owner-only (or admin), immediately revokes the partner's visibility, and is recorded in `consent_grants` history and the access log. History rows are retained rather than deleted.
- Optional purposes — bank statement import, mobile-money import, Fayda check, tax document use — are clearly marked as **integration not live** where no real integration exists. Granting such consent records the choice but imports no data.
- No information is sold or shared with unrelated organisations or for undisclosed purposes.

### 2.3 Tax concerns and lawful disclosure

- Birhan **does not determine, calculate or advise on tax liability** and does **not guarantee any tax outcome**.
- Birhan **does not file anything with tax authorities**.
- **No tax document is required** to use Birhan. If an SME voluntarily uploads a tax document, it is used only as supporting evidence of business activity, requires the optional `tax_document_use` consent, and can be withdrawn.
- Birhan **never promises immunity from lawful disclosure**: information may be disclosed where required by Ethiopian law, a valid court order, a lawful regulatory or law-enforcement request, or to establish/defend a legal claim; where legally permitted, requests are recorded and the SME is notified, but advance notice cannot be guaranteed.

### 2.4 Audit trail

`data_access_logs` records who accessed, downloaded or received SME information and why (actor, role, organisation/institution, action, resource, purpose, timestamp, detail). Recorded events include:

- `profile.viewed`, `profile.updated`, `financials.viewed`
- `credit.assessment_run`
- `document.uploaded`, `document.downloaded`, `document.reviewed`, `document.deleted`
- `financial_record.reviewed`
- `consent.granted`, `consent.withdrawn`
- `verification.viewed`, `documents.listed`
- `privacy_request.*`

The main `audit_logs` table also records privacy and verification actions. SMEs can review their own access, download and sharing history in the Trust Center.

### 2.5 Encryption

- **Identifiers at rest:** TIN, licence number, Fayda number and phone use a SQLAlchemy `EncryptedString` type (Fernet, AES-128-CBC + HMAC-SHA256). Legacy plaintext values remain readable and are encrypted on next write.
- **Documents at rest:** uploads are encrypted with `BRHENC1` magic + Fernet before touching disk; downloads decrypt only inside an access-checked endpoint and are served as attachments with `Cache-Control: no-store`.
- **In transit:** production deployments must terminate HTTPS/TLS at the reverse proxy; HSTS is enabled when `ENVIRONMENT=production` over HTTPS.
- **Key management:** `FIELD_ENCRYPTION_KEY` should be set to a dedicated key held in a secret manager; otherwise a key is derived from `JWT_SECRET` (development convenience). Key rotation is a production task.

### 2.6 Compliance position (not legal advice)

The design aligns with the principles of the Ethiopia Personal Data Protection Proclamation (PDPP): lawful basis, purpose limitation, data minimisation, accuracy, storage limitation, security and data-subject rights. This is a design position and requires **qualified Ethiopian legal review** before production. Production hosting of personal data should be in Ethiopia or an approved jurisdiction.

---

## 3. Evidence-based business verification

### 3.1 Four statuses

| Status | Meaning |
|---|---|
| `verified` | Independently confirmed through a reliable authorised source (e.g. bank/mobile-money provider confirmation reference). Never assigned merely because a document was uploaded. |
| `document_supported` | Supporting documents/statements were received and reviewed by an officer, but the figures are not independently confirmed by the source. |
| `self_reported` | Entered or uploaded by the SME without reviewed supporting evidence. |
| `needs_review` | A discrepancy, duplicate or missing item requires a human to review it. |

Status derivation for monthly records (in order):
1. An explicit officer decision is respected; if `verified` lacks a complete authorised source + reference + timestamp, it falls back to `needs_review`.
2. Otherwise a conflicting-source or amount flag → `needs_review`.
3. A period document with `verified` + authorised source → `verified`.
4. A period document marked `document_supported` → `document_supported`.
5. A record whose source is `bank_statement`, `mobile_money` or `assessor` → `document_supported` (no live source confirmation exists).
6. Otherwise → `self_reported`.

### 3.2 Document categories

Bank statement, mobile-money statement, sales receipt, invoice, expense record, business licence, registration/TIN document, tax document (optional), project report/evidence, other.

### 3.3 Checks performed

- **Financial consistency:** revenue spike >120% or drop >60% month-on-month; operating-expense ratio swing >25 points; digital inflow exceeding declared revenue; operating expenses exceeding revenue; round-multiple estimates; record gaps in last 12 months; stale records; conflicting revenue (>20%) between sources.
- **Document checks:** duplicate file hash against sibling documents (`duplicate_document`); future document date; date/period mismatch; statement amount differing >20% from declared revenue; transaction document exceeding declared revenue; negative stated amount.
- **Missing-evidence prompts:** months without supporting documents; licence marked held but not uploaded. These are informational and optional — declarations are accepted and limited formal records never automatically disqualify a business.
- **Human review:** every flag is a screening signal, not proof of fraud. Officers can request additional documents, record a reasoned decision, or mark `needs_review`.

### 3.4 Enforcing honest “verified”

Both document review and financial-record verification endpoints reject `verified` unless `authorized_source` and `authorized_ref` are supplied. Since no live integration is connected, seeded demonstration data is never marked `verified`; officer-reviewed statements are `document_supported`.

---

## 4. API reference (new endpoints)

All endpoints are under `/api` and require authentication except the public catalog.

### Privacy / Trust Center
- `GET /privacy/catalog` — public statement: categories, purposes, notices, rights.
- `GET /institutions` — active institutions available for sharing.
- `GET /smes/{id}/privacy` — Trust Center payload (active sharing, consent history, access log, verification summary, collected data, retention, privacy requests).
- `GET /smes/{id}/consents` · `POST /smes/{id}/consents` · `POST /smes/{id}/consents/{grant_id}/withdraw`
- `GET /smes/{id}/access-log`
- `POST /smes/{id}/privacy-requests` — correction / access / restriction / erasure / other (creates a human-review alert and access-log entry).

### Verification / evidence
- `GET /smes/{id}/verification` — full verification report (statuses, records, documents, checks, open requests, integration note, disclaimer).
- `GET /smes/{id}/documents` · `POST /smes/{id}/documents` (multipart; PDF/PNG/JPEG/WebP ≤ 8 MB) · `GET /smes/{id}/documents/{doc_id}/download` · `DELETE /smes/{id}/documents/{doc_id}` (owner, unreviewed documents only).
- `POST /smes/{id}/documents/{doc_id}/review` — credit officer/admin decision with reason; `verified` requires authorised source + reference.
- `POST /smes/{id}/financials/{record_id}/verify` — credit officer/admin record decision.
- `POST /smes/{id}/document-requests` · `POST /smes/{id}/document-requests/{request_id}/cancel`
- `GET /meta/verification` — status and category metadata.

---

## 5. Frontend

- **Trust & Privacy Center** (`/app/trust`, SME navigation): tax and lawful-disclosure notices; categories with reasons and required/optional flags; what Birhan holds; institutions with access; grant sharing to a chosen institution and categories; withdraw consent; optional connections; consent history; access/download/sharing history; verification status of financial records and documents; encrypted document upload/download/removal; retention, rights and privacy-request submission.
- **Verification workspace** (`/app/verification`, admin and credit-officer navigation): business selector; four-status summary; integration notice and fraud-accusation disclaimer; monthly records with source, status, linked documents and review action; uploaded documents with download, checks and review action; consistency checks tab; document requests. Marking `verified` requires entering the authorised source and reference. A link points to Credit assessment for the final human decision.
- **Business list / partner scoping:** financing partners only see shared businesses; back-end scoping is authoritative.

---

## 6. Tests

`backend/tests/test_privacy_verification.py` covers:
- Public catalog transparency, tax notice, lawful-disclosure notice, optional tax documents, non-live integration labels.
- Trust Center data for the seeded SME (active sharing, withdrawn consent history, access log incl. downloads, verification records, retention).
- Consent lifecycle: core consent cannot be withdrawn; sharing requires institution + valid categories; partner gains visibility on grant and loses it on withdrawal; other SMEs get 404; credit officer cannot withdraw owner consent; access events recorded.
- Document upload: stored encrypted (`BRHENC1`, no plaintext PDF), download decrypts and logs, duplicate and future-date flags produce `needs_review`, owner cannot review, officer cannot mark `verified` without authorised source + reference, reviewed documents cannot be deleted by owner.
- Financial record verification and document-request fulfilment; privacy requests create alerts and access-log entries.
- Field-level encryption at rest for TIN/phone/licence while API returns decrypted values to the owner.
- Verification metadata exposes the four statuses and states no live integration.

Run: `cd backend && python -m pytest -q`.

---

## 7. Limitations and next steps

- No live integration exists; independent verification can only be recorded manually against a real authorised-source reference. Real integrations require signed institutional agreements, technical certification and lawful basis.
- Encryption keys are configuration-managed; production needs a KMS/secret manager and rotation policy.
- Legal wording is aligned with PDPP principles but is not legal advice; qualified Ethiopian counsel should review the privacy statement, retention schedule and consent language before production.
- Retention/erasure is surfaced through requests and admin review; automated deletion workflows and legal holds are roadmap work.
- Malware scanning / content inspection of uploads and private object storage belong in the production hardening phase.
- Verification checks are heuristic screening signals; calibration and evaluation on consented real data are required before relying on them operationally.
