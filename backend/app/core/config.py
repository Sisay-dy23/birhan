from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]

DEFAULT_JWT_SECRET = "dev-only-change-me-in-production-2f8a1c9d7e4b6a0f"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(BASE_DIR / ".env"), extra="ignore")

    app_name: str = "Birhan Financial Intelligence API"
    environment: str = "development"  # development | staging | production
    # SQLite is the zero-setup default for local demonstration.
    # PostgreSQL in production: postgresql+psycopg://birhan:birhan@localhost:5432/birhan
    database_url: str = f"sqlite:///{(BASE_DIR / 'birhan.db').as_posix()}"
    jwt_secret: str = DEFAULT_JWT_SECRET
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173"
    upload_dir: str = str(BASE_DIR / "uploads")
    artifact_dir: str = str(BASE_DIR / "artifacts")
    max_upload_bytes: int = 8 * 1024 * 1024
    # Dedicated key for field-level and document encryption when set.
    # If empty, a key is derived from jwt_secret (development default).
    field_encryption_key: str = ""
    # Public privacy-policy statement version recorded against each consent.
    consent_statement_version: str = "2026-12"
    demo_seed: bool = True
    # API documentation can be disabled in hardened production deployments.
    docs_enabled: bool = True
    # Lightweight in-process rate limits (per client IP). Replace with a shared
    # store (e.g. Redis) when running multiple workers behind a load balancer.
    rate_limit_enabled: bool = True
    rate_limit_global_per_minute: int = 600
    rate_limit_login_per_window: int = 30
    rate_limit_window_seconds: int = 300
    # Comma-separated list of trusted proxy IPs (empty = use direct client host).
    trusted_proxies: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() in ("production", "prod")

    @property
    def trusted_proxy_list(self) -> list[str]:
        return [p.strip() for p in self.trusted_proxies.split(",") if p.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
