"""Day 10 security, header, rate-limit, SQL-injection, and config safety tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.core.rate_limit import SlidingWindowRateLimiter
from backend.app.main import app


def test_01_security_headers_present_on_api_responses() -> None:
    with TestClient(app) as client:
        resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert resp.headers.get("Cache-Control") == "no-store"


def test_02_rate_limiter_blocks_excess_requests_with_429() -> None:
    limiter = SlidingWindowRateLimiter()
    limiter.check("client1:/test", max_requests=2, window_seconds=60)
    limiter.check("client1:/test", max_requests=2, window_seconds=60)
    with pytest.raises(HTTPException) as exc_info:
        limiter.check("client1:/test", max_requests=2, window_seconds=60)
    assert exc_info.value.status_code == 429
    assert exc_info.value.headers is not None
    assert "Retry-After" in exc_info.value.headers


def test_03_sql_injection_payload_handled_safely_by_orm() -> None:
    with TestClient(app) as client:
        resp = client.get("/api/v1/predictions/history?module=' OR 1=1--")
    assert resp.status_code == 200
    assert resp.json()["count"] == 0
    assert resp.json()["items"] == []


def test_04_production_weak_secret_detector() -> None:
    weak = Settings(app_env="production", jwt_secret_key="change-me-to-a-long-random-string")
    assert weak.is_production() is True
    assert weak.has_weak_jwt_secret() is True

    strong = Settings(app_env="production", jwt_secret_key="x" * 48)
    assert strong.has_weak_jwt_secret() is False


def test_05_no_secrets_committed_in_env_examples() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    for fname in (".env.example", ".env.production.example"):
        text = (repo_root / fname).read_text(encoding="utf-8")
        assert "sk-" not in text
        assert "ghp_" not in text
        assert "eyJ" not in text  # no real JWT tokens
