import redis.exceptions
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.rate_limit import RedisRateLimiter, check_account_login_limit
from app.main import app


class _FailingRedis:
    def eval(self, *args, **kwargs):
        raise redis.exceptions.ConnectionError("redis down")


def test_rate_limiter_fails_closed_in_production(monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "rate_limit_fail_closed", True)
    limiter = RedisRateLimiter(redis_client=_FailingRedis())
    result = limiter.check("kognit:rl:test:prod", limit=5, window_seconds=60)
    assert result.allowed is False
    assert result.unavailable is True


def test_account_login_rate_limit_blocks(monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "rate_limit_auth_account_per_minute", 2)

    class _CountingRedis:
        def __init__(self):
            self.counts = {}

        def eval(self, _script, _n, key, window):
            self.counts[key] = self.counts.get(key, 0) + 1
            return self.counts[key], window

    monkeypatch.setattr("app.core.rate_limit.rate_limiter", RedisRateLimiter(_CountingRedis()))

    check_account_login_limit("victim@example.com")
    check_account_login_limit("victim@example.com")
    with pytest.raises(HTTPException) as exc:
        check_account_login_limit("victim@example.com")
    assert exc.value.status_code == 429
    # Different account unaffected
    check_account_login_limit("other@example.com")


def test_security_headers_and_auth_guards_via_http():
    client = TestClient(app)

    # Protected document endpoints reject unauthenticated requests
    assert client.get("/documents").status_code == 401
    assert client.get("/documents/jobs/fakejob").status_code == 401
    assert client.get("/documents/files/fakedoc").status_code == 401

    # Security headers present on responses
    res = client.get("/auth/csrf")
    assert res.status_code == 200
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "SAMEORIGIN"
    assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert res.headers.get("cache-control") == "no-store"

    # Untrusted CORS origin is not reflected
    cors = client.options(
        "/courses",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert cors.headers.get("access-control-allow-origin") != "https://evil.example.com"
    assert cors.headers.get("access-control-allow-origin") != "*"
