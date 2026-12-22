import types
import uuid

import pytest
import redis
import redis.exceptions
from fastapi import HTTPException, Response
from starlette.requests import Request

from app.core import rate_limit as rl_module
from app.core.config import settings
from app.core.rate_limit import (
    RedisRateLimiter,
    check_chat_rate_limit,
    get_client_ip,
    rate_limit_auth,
)


class FakeRedis:
    def __init__(self):
        self.counts = {}
        self.ttls = {}

    def eval(self, _script, _numkeys, key, window_seconds):
        self.counts[key] = self.counts.get(key, 0) + 1
        if self.counts[key] == 1:
            self.ttls[key] = int(window_seconds)
        return [self.counts[key], self.ttls[key]]


class BrokenRedis:
    def eval(self, *args, **kwargs):
        raise redis.exceptions.ConnectionError("Redis is down")


def _make_request(headers=None, client_host="127.0.0.1") -> Request:
    raw_headers = [
        (k.lower().encode("latin-1"), v.encode("latin-1"))
        for k, v in (headers or {}).items()
    ]
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/auth/login",
        "headers": raw_headers,
        "client": (client_host, 12345),
    }
    return Request(scope)


def test_limiter_allows_then_blocks(monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    limiter = RedisRateLimiter(redis_client=FakeRedis())

    r1 = limiter.check("test:k1", limit=2, window_seconds=60)
    r2 = limiter.check("test:k1", limit=2, window_seconds=60)
    r3 = limiter.check("test:k1", limit=2, window_seconds=60)

    assert r1.allowed is True and r1.remaining == 1
    assert r2.allowed is True and r2.remaining == 0
    assert r3.allowed is False and r3.remaining == 0 and r3.retry_after > 0


def test_limiter_fail_open_on_redis_error(monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    limiter = RedisRateLimiter(redis_client=BrokenRedis())
    result = limiter.check("test:broken", limit=1, window_seconds=60)

    assert result.allowed is True
    assert result.limit == 1


def test_limiter_respects_disabled_flag(monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", False)
    limiter = RedisRateLimiter(redis_client=FakeRedis())

    for _ in range(5):
        res = limiter.check("test:off", limit=1, window_seconds=60)
        assert res.allowed is True


def test_get_client_ip_ignores_untrusted_proxy_headers(monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxies", "")
    req_spoof = _make_request(
        headers={"X-Forwarded-For": "203.0.113.10", "X-Real-IP": "198.51.100.7"},
        client_host="192.0.2.5",
    )
    assert get_client_ip(req_spoof) == "192.0.2.5"

    monkeypatch.setattr(settings, "trusted_proxies", "10.0.0.0/8")
    req_trusted_xff = _make_request(
        headers={"X-Forwarded-For": "198.51.100.99, 203.0.113.10, 10.0.0.1"},
        client_host="10.0.0.2",
    )
    assert get_client_ip(req_trusted_xff) == "203.0.113.10"

    req_trusted_real = _make_request(
        headers={"X-Real-IP": "198.51.100.7"},
        client_host="10.0.0.2",
    )
    assert get_client_ip(req_trusted_real) == "198.51.100.7"


def test_rate_limit_chat_minute_and_user_isolation(monkeypatch):
    fake_limiter = RedisRateLimiter(redis_client=FakeRedis())
    monkeypatch.setattr(rl_module, "rate_limiter", fake_limiter)
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "rate_limit_chat_per_minute", 2)
    monkeypatch.setattr(settings, "rate_limit_chat_per_day", 10)

    user_a = str(uuid.uuid4())
    user_b = str(uuid.uuid4())

    r1 = check_chat_rate_limit(user_a)
    r2 = check_chat_rate_limit(user_a)
    assert r1.remaining == 1
    assert r2.remaining == 0

    with pytest.raises(HTTPException) as exc:
        check_chat_rate_limit(user_a)
    assert exc.value.status_code == 429
    assert "Retry-After" in exc.value.headers

    # Different user is not affected
    rb = check_chat_rate_limit(user_b)
    assert rb.allowed is True and rb.remaining == 1


def test_rate_limit_chat_daily_limit(monkeypatch):
    fake_limiter = RedisRateLimiter(redis_client=FakeRedis())
    monkeypatch.setattr(rl_module, "rate_limiter", fake_limiter)
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "rate_limit_chat_per_minute", 100)
    monkeypatch.setattr(settings, "rate_limit_chat_per_day", 2)

    user = str(uuid.uuid4())
    check_chat_rate_limit(user)
    check_chat_rate_limit(user)

    with pytest.raises(HTTPException) as exc:
        check_chat_rate_limit(user)
    assert exc.value.status_code == 429
    assert "Daily chat limit" in exc.value.detail


def test_rate_limit_auth_ip_isolation_and_headers(monkeypatch):
    fake_limiter = RedisRateLimiter(redis_client=FakeRedis())
    monkeypatch.setattr(rl_module, "rate_limiter", fake_limiter)
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "rate_limit_auth_per_minute", 2)

    req_ip1 = _make_request(client_host="10.0.0.1")
    req_ip2 = _make_request(client_host="10.0.0.2")

    resp1 = Response()
    rate_limit_auth(request=req_ip1, response=resp1)
    assert resp1.headers["X-RateLimit-Limit"] == "2"
    assert resp1.headers["X-RateLimit-Remaining"] == "1"

    resp2 = Response()
    rate_limit_auth(request=req_ip1, response=resp2)
    assert resp2.headers["X-RateLimit-Remaining"] == "0"

    with pytest.raises(HTTPException) as exc:
        rate_limit_auth(request=req_ip1, response=Response())
    assert exc.value.status_code == 429
    assert "Retry-After" in exc.value.headers

    # Second IP is unaffected
    resp_other = Response()
    rate_limit_auth(request=req_ip2, response=resp_other)
    assert resp_other.headers["X-RateLimit-Remaining"] == "1"


def test_live_redis_lua_rate_limiter(monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    client = redis.Redis(
        host=settings.redis_host,
        port=settings.redis_port,
        decode_responses=True,
        socket_connect_timeout=1.5,
    )
    try:
        client.ping()
    except redis.exceptions.RedisError:
        pytest.skip("Live Redis is not reachable")

    test_key = f"kognit:rl:test:{uuid.uuid4().hex}"
    limiter = RedisRateLimiter(redis_client=client)
    try:
        r1 = limiter.check(test_key, limit=2, window_seconds=30)
        r2 = limiter.check(test_key, limit=2, window_seconds=30)
        r3 = limiter.check(test_key, limit=2, window_seconds=30)

        assert r1.allowed is True and r1.remaining == 1
        assert r2.allowed is True and r2.remaining == 0
        assert r3.allowed is False and 1 <= r3.retry_after <= 30
    finally:
        client.delete(test_key)
