"""Integration-readiness interfaces for external financial data providers.

IMPORTANT: nothing in this module talks to a live external service. Each
adapter describes the contract a real integration must satisfy and returns
clearly labelled *simulated* responses for demonstration and testing.

Real integrations require: a signed data-sharing agreement, explicit consent
recorded in the SME consent scope, approved API credentials stored outside
source control, mutual TLS or equivalent transport security, and audit logging.
"""

from __future__ import annotations

import hashlib
import re
from abc import ABC, abstractmethod
from typing import Any


class IntegrationAdapter(ABC):
    slug: str
    name: str
    category: str
    description: str
    capabilities: list[str]
    required_consent: list[str]
    required_config: list[str]
    live: bool = False

    def status(self) -> dict[str, Any]:
        return {
            "slug": self.slug,
            "name": self.name,
            "category": self.category,
            "description": self.description,
            "mode": "simulated",
            "live": False,
            "status": "mock_adapter_ready",
            "capabilities": self.capabilities,
            "required_consent": self.required_consent,
            "required_config": self.required_config,
            "note": "Simulated adapter for demonstration. No live external connection or credential is configured.",
        }

    @abstractmethod
    def simulate(self, **kwargs: Any) -> dict[str, Any]:  # pragma: no cover - interface
        ...


class FaydaIdentityAdapter(IntegrationAdapter):
    slug = "fayda"
    name = "Fayda National ID (eKYC)"
    category = "Identity"
    description = "Verify the business owner's identity against Fayda. Optional for applicants; never a condition for human review."
    capabilities = ["identity_format_check", "ekyc_match (planned)", "consent_reference"]
    required_consent = ["identity_verification"]
    required_config = ["FAYDA_CLIENT_ID", "FAYDA_CLIENT_SECRET", "FAYDA_API_BASE_URL"]

    def simulate(self, **kwargs: Any) -> dict[str, Any]:
        number = str(kwargs.get("fayda_number") or "").strip()
        fmt_ok = bool(re.fullmatch(r"\d{12}", number))
        return {
            "simulated": True,
            "live": False,
            "provider": "fayda",
            "identity_confirmed": False,
            "format_valid": fmt_ok,
            "checks": [
                {"check": "12-digit format", "passed": fmt_ok, "simulated": True},
                {"check": "live registry match", "passed": None, "simulated": False, "detail": "Not performed — no live Fayda connection."},
            ],
            "note": "Simulated response. Format was checked locally; no identity was verified with Fayda.",
        }


class BankStatementAdapter(IntegrationAdapter):
    slug = "bank_statement"
    name = "Bank statement / open finance feed"
    category = "Banking data"
    description = "Import verified bank statement summaries to raise financial data confidence. Optional; declarations remain accepted."
    capabilities = ["statement_summary (planned)", "balance_verification (planned)"]
    required_consent = ["credit_assessment"]
    required_config = ["BANK_PARTNER_API_KEY", "BANK_PARTNER_API_URL", "BANK_PARTNER_CERT"]

    def simulate(self, **kwargs: Any) -> dict[str, Any]:
        sme_id = int(kwargs.get("sme_id") or 0)
        months = int(kwargs.get("months") or 6)
        seed = int(hashlib.sha256(f"bank:{sme_id}".encode()).hexdigest()[:8], 16)
        inflow = 180_000 + (seed % 120) * 1_500
        outflow = int(inflow * (0.68 + (seed % 10) / 100))
        return {
            "simulated": True,
            "live": False,
            "provider": "bank_statement",
            "months_covered": months,
            "sample_summary": {
                "avg_monthly_inflow_etb": inflow,
                "avg_monthly_outflow_etb": outflow,
                "avg_monthly_digital_inflow_etb": int(inflow * 0.32),
                "closing_balance_etb": outflow,
            },
            "verified_by_provider": False,
            "note": "Synthetic sample summary generated for the demo. It is NOT a real bank record and must not be used in a credit decision.",
        }


class MobileMoneyAdapter(IntegrationAdapter):
    slug = "mobile_money"
    name = "Mobile-money merchant statement"
    category = "Payments data"
    description = "Import merchant wallet inflows to evidence cash flow for businesses with thin formal records."
    capabilities = ["wallet_inflow_summary (planned)"]
    required_consent = ["credit_assessment"]
    required_config = ["MOBILE_MONEY_API_KEY", "MOBILE_MONEY_PARTNER_ID"]

    def simulate(self, **kwargs: Any) -> dict[str, Any]:
        sme_id = int(kwargs.get("sme_id") or 0)
        months = int(kwargs.get("months") or 6)
        seed = int(hashlib.sha256(f"mm:{sme_id}".encode()).hexdigest()[:8], 16)
        return {
            "simulated": True,
            "live": False,
            "provider": "mobile_money",
            "months_covered": months,
            "sample_summary": {
                "avg_monthly_inflow_etb": 45_000 + (seed % 60) * 1_000,
                "active_months": min(months, 4 + seed % 3),
            },
            "verified_by_provider": False,
            "note": "Synthetic sample summary for the demo. No live mobile-money connection is configured.",
        }


class CreditBureauAdapter(IntegrationAdapter):
    slug = "credit_bureau"
    name = "Credit bureau / credit registry"
    category = "Credit history"
    description = "Retrieve existing credit obligations and repayment history where the applicant consents."
    capabilities = ["obligations_lookup (planned)", "repayment_history (planned)"]
    required_consent = ["credit_assessment"]
    required_config = ["BUREAU_PARTNER_ID", "BUREAU_API_KEY", "BUREAU_API_URL"]

    def simulate(self, **kwargs: Any) -> dict[str, Any]:
        return {
            "simulated": True,
            "live": False,
            "provider": "credit_bureau",
            "records_found": None,
            "note": "Simulated adapter only. No credit bureau record was retrieved.",
        }


ADAPTERS: list[IntegrationAdapter] = [
    FaydaIdentityAdapter(),
    BankStatementAdapter(),
    MobileMoneyAdapter(),
    CreditBureauAdapter(),
]
ADAPTER_MAP: dict[str, IntegrationAdapter] = {a.slug: a for a in ADAPTERS}


def integration_statuses() -> list[dict[str, Any]]:
    return [a.status() for a in ADAPTERS]


def simulate_bank_summary(sme_id: int, months: int = 6) -> dict[str, Any]:
    return ADAPTER_MAP["bank_statement"].simulate(sme_id=sme_id, months=months)


def simulate_fayda_check(fayda_number: str) -> dict[str, Any]:
    return ADAPTER_MAP["fayda"].simulate(fayda_number=fayda_number)
