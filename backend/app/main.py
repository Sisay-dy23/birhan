"""Birhan Financial Intelligence API — FastAPI application entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import DEFAULT_JWT_SECRET, settings
from app.core.database import Base, engine
from app.core.migrations import run_safe_migrations
from app.core.ratelimit import SlidingWindowLimiter
from app.routers import (
    admin,
    alerts,
    applications,
    auth,
    credit,
    dashboard,
    integrations,
    marketplace,
    privacy,
    projects,
    reports,
    smes,
    verification,
)

log = logging.getLogger("birhan")

_login_limiter = SlidingWindowLimiter(settings.rate_limit_login_per_window, settings.rate_limit_window_seconds)
_global_limiter = SlidingWindowLimiter(settings.rate_limit_global_per_minute, 60)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.is_production and settings.jwt_secret == DEFAULT_JWT_SECRET:
        raise RuntimeError("JWT_SECRET must be changed before running with ENVIRONMENT=production.")
    Base.metadata.create_all(bind=engine)
    run_safe_migrations(engine)
    if settings.demo_seed:
        from app.seed import seed_if_empty

        seed_if_empty()
    yield


docs_enabled = settings.docs_enabled and not settings.is_production
app = FastAPI(
    title=settings.app_name,
    version="1.1.0",
    description=(
        "Integrated SME financing intelligence platform for Ethiopia: alternative-data credit "
        "assessment, intelligent project monitoring and digital financing access. "
        "All demo data is synthetic. Integration endpoints are clearly labelled simulated adapters."
    ),
    lifespan=lifespan,
    docs_url="/docs" if docs_enabled else None,
    redoc_url="/redoc" if docs_enabled else None,
    openapi_url="/openapi.json" if docs_enabled else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _client_ip(request: Request) -> str:
    host = request.client.host if request.client else "unknown"
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if forwarded and host in settings.trusted_proxy_list:
        return forwarded
    return host


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if settings.rate_limit_enabled and request.url.path.startswith("/api/"):
        ip = _client_ip(request)
        if request.url.path == "/api/auth/login" and request.method == "POST":
            allowed, retry = _login_limiter.allow(f"login:{ip}")
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many sign-in attempts. Please wait and try again."},
                    headers={"Retry-After": str(retry)},
                )
        allowed, retry = _global_limiter.allow(ip)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please slow down."},
                headers={"Retry-After": str(retry)},
            )
    return await call_next(request)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
        response.headers.setdefault("Pragma", "no-cache")
    if settings.is_production and request.url.scheme == "https":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    # Log a short reference on the server only; never leak stack traces or data to clients.
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/api/health", tags=["system"])
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "app": settings.app_name, "environment": settings.environment, "version": app.version}


for r in (auth, smes, credit, marketplace, applications, projects, alerts, dashboard, admin, reports, integrations, privacy, verification):
    app.include_router(r.router, prefix="/api")
