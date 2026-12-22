import ipaddress
import logging
from dataclasses import dataclass
from typing import Optional

import redis
import redis.exceptions
from fastapi import HTTPException, Request, Response, status

from app.core.config import settings

logger = logging.getLogger("kognit.rate_limit")

_FIXED_WINDOW_LUA = """
local current = redis.call("INCR", KEYS[1])
if current == 1 then
    redis.call("EXPIRE", KEYS[1], ARGV[1])
end
local ttl = redis.call("TTL", KEYS[1])
if ttl < 0 then
    redis.call("EXPIRE", KEYS[1], ARGV[1])
    ttl = tonumber(ARGV[1])
end
return {current, ttl}
"""


@dataclass
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    retry_after: int


def _parse_trusted_proxies(raw: str):
    networks = []
    for item in (raw or "").split(","):
        entry = item.strip()
        if not entry:
            continue
        try:
            networks.append(ipaddress.ip_network(entry, strict=False))
        except ValueError:
            logger.warning("Ignoring invalid trusted proxy entry: %s", entry)
    return networks


def _is_trusted_proxy(host: str, networks) -> bool:
    if not host or not networks:
        return False
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    return any(addr in net for net in networks)


def get_client_ip(request: Request) -> str:
    peer_host = request.client.host if request.client and request.client.host else ""
    trusted_networks = _parse_trusted_proxies(settings.trusted_proxies)

    if _is_trusted_proxy(peer_host, trusted_networks):
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            hops = [hop.strip() for hop in forwarded_for.split(",") if hop.strip()]
            for hop in reversed(hops):
                if not _is_trusted_proxy(hop, trusted_networks):
                    return hop

        real_ip = request.headers.get("x-real-ip")
        if real_ip and real_ip.strip():
            return real_ip.strip()

    return peer_host or "unknown"


class RedisRateLimiter:
    def __init__(self, redis_client: Optional[redis.Redis] = None):
        self.redis = redis_client or redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            decode_responses=True,
            socket_connect_timeout=1.5,
            socket_timeout=1.5,
        )

    def check(
        self,
        key: str,
        limit: int,
        window_seconds: int,
    ) -> RateLimitResult:
        if not settings.rate_limit_enabled or limit <= 0:
            return RateLimitResult(
                allowed=True,
                limit=limit,
                remaining=limit,
                retry_after=0,
            )

        try:
            count, ttl = self.redis.eval(
                _FIXED_WINDOW_LUA,
                1,
                key,
                window_seconds,
            )
            count = int(count)
            ttl = max(int(ttl), 1)
        except redis.exceptions.RedisError as exc:
            logger.warning(
                "Redis unavailable during rate limit check for %s (fail-open): %s",
                key,
                exc,
            )
            return RateLimitResult(
                allowed=True,
                limit=limit,
                remaining=limit,
                retry_after=0,
            )

        remaining = max(limit - count, 0)
        if count > limit:
            return RateLimitResult(
                allowed=False,
                limit=limit,
                remaining=0,
                retry_after=ttl,
            )

        return RateLimitResult(
            allowed=True,
            limit=limit,
            remaining=remaining,
            retry_after=ttl,
        )


rate_limiter = RedisRateLimiter()


def _apply_headers(response: Response, result: RateLimitResult) -> None:
    response.headers["X-RateLimit-Limit"] = str(result.limit)
    response.headers["X-RateLimit-Remaining"] = str(result.remaining)
    response.headers["X-RateLimit-Reset"] = str(result.retry_after)


def check_chat_rate_limit(user_id: str) -> RateLimitResult:
    minute_result = rate_limiter.check(
        key=f"kognit:rl:chat:min:{user_id}",
        limit=settings.rate_limit_chat_per_minute,
        window_seconds=60,
    )
    if not minute_result.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "High traffic right now — please wait "
                f"{minute_result.retry_after} seconds and try again."
            ),
            headers={"Retry-After": str(minute_result.retry_after)},
        )

    day_result = rate_limiter.check(
        key=f"kognit:rl:chat:day:{user_id}",
        limit=settings.rate_limit_chat_per_day,
        window_seconds=86400,
    )
    if not day_result.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "Daily chat limit reached for your account. "
                "Please try again tomorrow."
            ),
            headers={"Retry-After": str(day_result.retry_after)},
        )

    return minute_result


def rate_limit_auth(
    request: Request,
    response: Response,
) -> None:
    client_ip = get_client_ip(request)
    result = rate_limiter.check(
        key=f"kognit:rl:auth:min:{client_ip}",
        limit=settings.rate_limit_auth_per_minute,
        window_seconds=60,
    )
    if not result.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "Too many authentication attempts. "
                f"Please wait {result.retry_after} seconds and try again."
            ),
            headers={"Retry-After": str(result.retry_after)},
        )

    _apply_headers(response, result)
