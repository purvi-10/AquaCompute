"""Production rate limiting and brute-force protection module for AquaCompute.

Features:
- Redis atomic sliding-window storage via Lua scripting (zero TOCTOU race conditions).
- Configurable production failure policy (RATE_LIMIT_DEGRADED_MODE=fail_closed|degrade).
- Sensitive credential redaction for Redis URLs in all logs.
- Safe client IP resolution with full IPv4/IPv6 address and CIDR range validation.
- Multi-dimensional throttling (per-IP, per-user, and per-account).
- Anti-enumeration login brute-force defense.
- Internal service-to-service authentication exemptions restricted to compute/prediction routes.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import logging
import os
import re
import threading
import time
import uuid
from collections import defaultdict, deque
from typing import Any

from fastapi import HTTPException, Request

logger = logging.getLogger("aquacompute.ratelimiter")


# ============================================================================
# 1. Redis URL Sanitization & Logging Safety
# ============================================================================

def sanitize_redis_url(url: str) -> str:
    """Mask user credentials in Redis URLs for safe logging.

    Examples:
    - redis://:secret123@localhost:6379/0 -> redis://:***@localhost:6379/0
    - redis://admin:pass@redis.internal:6379/0 -> redis://admin:***@redis.internal:6379/0
    """
    if not url:
        return ""
    masked = re.sub(r"://([^:@]+):[^@]+@", r"://\1:***@", url)
    masked = re.sub(r"://:[^@]+@", r"://:***@", masked)
    return masked


# ============================================================================
# 2. Proxy & IP Parsing with CIDR Support
# ============================================================================

def parse_trusted_proxies(trusted_proxies_cfg: str) -> list[ipaddress.IPv4Network | ipaddress.IPv6Network | str]:
    """Parse comma-separated list of exact IPs, IPv4/IPv6 CIDRs, or '*'."""
    if not trusted_proxies_cfg or not trusted_proxies_cfg.strip():
        return []

    networks = []
    for item in trusted_proxies_cfg.split(","):
        entry = item.strip()
        if not entry:
            continue
        if entry == "*":
            networks.append("*")
            continue
        try:
            net = ipaddress.ip_network(entry, strict=False)
            networks.append(net)
        except ValueError as exc:
            raise ValueError(f"Invalid TRUSTED_PROXIES entry '{entry}': {exc}") from exc
    return networks


def is_ip_trusted(ip_str: str, trusted_networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network | str]) -> bool:
    """Determine whether an IP address belongs to any configured trusted network."""
    if not trusted_networks:
        return False
    if "*" in trusted_networks:
        return True
    try:
        ip_obj = ipaddress.ip_address(ip_str.strip())
    except ValueError:
        return False

    for net in trusted_networks:
        if isinstance(net, (ipaddress.IPv4Network, ipaddress.IPv6Network)):
            if ip_obj in net:
                return True
    return False


def get_client_ip(request: Request) -> str:
    """Safely resolve the client IP address without trusting arbitrary forwarding headers.

    Security model:
    - Default: Uses direct socket peer IP (request.client.host).
    - If TRUSTED_PROXIES is configured (comma-separated list of exact IPs and/or CIDR subnets):
      Inspects X-Forwarded-For only when the direct peer is a trusted proxy, extracting the
      rightmost untrusted client IP.
    """
    peer_ip = request.client.host if request.client else "127.0.0.1"
    trusted_proxies_cfg = os.getenv("TRUSTED_PROXIES", "").strip()
    if not trusted_proxies_cfg:
        return peer_ip

    trusted_networks = parse_trusted_proxies(trusted_proxies_cfg)
    if not is_ip_trusted(peer_ip, trusted_networks):
        return peer_ip

    xff = request.headers.get("X-Forwarded-For")
    if not xff:
        return peer_ip

    ips = [i.strip() for i in xff.split(",") if i.strip()]
    for ip in reversed(ips):
        if not is_ip_trusted(ip, trusted_networks):
            return ip

    return ips[0] if ips else peer_ip


# ============================================================================
# 3. Storage Backends: In-Memory & Redis Atomic Lua Script
# ============================================================================

class InMemorySlidingWindowStorage:
    """Thread-safe in-memory sliding-window log storage backend."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._storage: dict[str, deque[float]] = defaultdict(deque)

    def is_allowed(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int, int]:
        now = time.time()
        cutoff = now - window_seconds

        with self._lock:
            timestamps = self._storage[key]
            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()

            count = len(timestamps)
            if count >= limit:
                oldest = timestamps[0]
                retry_after = max(1, int(oldest + window_seconds - now))
                return False, 0, retry_after

            timestamps.append(now)
            remaining = limit - (count + 1)
            return True, remaining, 0

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._storage.clear()
            else:
                self._storage.pop(key, None)


REDIS_SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]
local cutoff = now - window

-- 1. Remove expired entries
redis.call('ZREMRANGEBYSCORE', key, '-inf', cutoff)

-- 2. Count active requests within the window
local current_count = redis.call('ZCARD', key)

-- 3. Check limit and insert atomically if admitted
if current_count < limit then
    redis.call('ZADD', key, now, member)
    redis.call('EXPIRE', key, math.ceil(window + 5))
    local remaining = limit - (current_count + 1)
    return {1, remaining, 0}
else
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local retry_after = window
    if oldest and #oldest >= 2 then
        local oldest_ts = tonumber(oldest[2])
        retry_after = math.max(1, math.floor(oldest_ts + window - now))
    end
    return {0, 0, retry_after}
end
"""


class RedisSlidingWindowStorage:
    """Distributed Redis sliding-window log storage backend using atomic Lua script execution."""

    def __init__(self, redis_client: Any) -> None:
        self.redis = redis_client
        try:
            self._script = self.redis.register_script(REDIS_SLIDING_WINDOW_LUA)
        except Exception:
            self._script = None

    def is_allowed(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int, int]:
        now = time.time()
        redis_key = f"ratelimit:{key}"
        unique_member = f"{now}:{uuid.uuid4().hex}"

        if self._script:
            res = self._script(keys=[redis_key], args=[now, window_seconds, limit, unique_member])
        else:
            res = self.redis.eval(REDIS_SLIDING_WINDOW_LUA, 1, redis_key, now, window_seconds, limit, unique_member)

        is_allowed = bool(res[0])
        remaining = int(res[1])
        retry_after = int(res[2])
        return is_allowed, remaining, retry_after

    def reset(self, key: str | None = None) -> None:
        if key is None:
            for k in self.redis.scan_iter("ratelimit:*"):
                self.redis.delete(k)
        else:
            self.redis.delete(f"ratelimit:{key}")


# ============================================================================
# 4. RateLimiter Coordinator & Degraded Mode Policy
# ============================================================================

def is_production_env() -> bool:
    """Return True if the current runtime environment is production."""
    env = (
        os.getenv("ENVIRONMENT", "").strip().lower()
        or os.getenv("AQUACOMPUTE_ENV", "").strip().lower()
        or os.getenv("ENV", "").strip().lower()
    )
    return env in ("prod", "production")


def get_degraded_mode() -> str:
    """Resolve and validate the rate limit storage failure policy.

    Modes:
    - 'fail_closed': In production, if Redis is down or unconfigured, reject sensitive requests with HTTP 503.
    - 'degrade': Fall back to local in-memory storage (with warning logged).

    Defaults:
    - Production: 'fail_closed'
    - Development/Testing: 'degrade'
    """
    mode = os.getenv("RATE_LIMIT_DEGRADED_MODE", "").strip().lower()
    if mode:
        if mode not in ("fail_closed", "degrade"):
            raise ValueError(
                f"Invalid RATE_LIMIT_DEGRADED_MODE '{mode}'. Allowed values: 'fail_closed', 'degrade'."
            )
        return mode

    return "fail_closed" if is_production_env() else "degrade"


class BrokenRedisStorage:
    """Sentinel storage representing a failed or missing Redis connection in fail_closed mode."""

    def __init__(self, exc: Exception) -> None:
        self.exc = exc

    def is_allowed(self, *args, **kwargs) -> tuple[bool, int, int]:
        raise self.exc


class RateLimiter:
    """Multi-backend rate limiter coordinating Redis atomic Lua execution and in-memory fallback."""

    def __init__(self) -> None:
        self._in_memory = InMemorySlidingWindowStorage()
        self._redis: Any | None = None
        self._init_redis()

    def _init_redis(self) -> None:
        redis_url = os.getenv("REDIS_URL") or os.getenv("AQUACOMPUTE_REDIS_URL")
        mode = get_degraded_mode()
        if not redis_url:
            if mode == "fail_closed":
                logger.error(
                    "RateLimiter: REDIS_URL is not configured in production fail_closed mode. "
                    "Refusing in-memory fallback; sensitive requests will fail-closed with HTTP 503."
                )
                self._redis = BrokenRedisStorage(
                    RuntimeError("REDIS_URL environment variable is required in production fail_closed mode.")
                )
            else:
                self._redis = None
            return

        safe_url = sanitize_redis_url(redis_url)
        try:
            import redis
            client = redis.Redis.from_url(redis_url, socket_connect_timeout=1.5, socket_timeout=1.5)
            client.ping()
            self._redis = RedisSlidingWindowStorage(client)
            logger.info("RateLimiter: connected to Redis backend at %s", safe_url)
        except Exception as exc:
            if mode == "fail_closed":
                logger.error(
                    "RateLimiter: failed to connect to Redis at %s (%s) in fail_closed mode.",
                    safe_url, exc
                )
                self._redis = BrokenRedisStorage(exc)
            else:
                logger.warning(
                    "RateLimiter: failed to connect to Redis at %s (%s). Falling back to in-memory sliding window.",
                    safe_url, exc
                )
                self._redis = None

    def check(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int, int]:
        """Check if request is allowed under the given limit and window.

        Returns: (is_allowed, remaining, retry_after_seconds)
        """
        if os.getenv("RATE_LIMIT_ENABLED", "true").lower() in ("false", "0"):
            return True, limit, 0

        if self._redis is not None:
            try:
                return self._redis.is_allowed(key, limit, window_seconds)
            except Exception as exc:
                mode = get_degraded_mode()
                safe_url = sanitize_redis_url(os.getenv("REDIS_URL") or os.getenv("AQUACOMPUTE_REDIS_URL") or "")
                if mode == "fail_closed":
                    logger.error(
                        "RateLimiter: Redis storage failure in fail_closed mode (%s at %s). Rejecting request with HTTP 503.",
                        exc, safe_url
                    )
                    raise HTTPException(
                        status_code=503,
                        detail="Rate limit storage service unavailable. Please retry later.",
                        headers={"Retry-After": "30"},
                    )
                else:
                    logger.warning(
                        "RateLimiter: Redis storage failure (%s at %s). Operating in degraded mode (in-memory fallback).",
                        exc, safe_url
                    )

        return self._in_memory.is_allowed(key, limit, window_seconds)

    def enforce(
        self,
        key: str,
        limit: int,
        window_seconds: int,
        detail: str = "Too many requests. Please try again later.",
    ) -> None:
        """Enforce rate limit, raising HTTP 429 or HTTP 503 if exceeded or storage unavailable."""
        allowed, remaining, retry_after = self.check(key, limit, window_seconds)
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail=detail,
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": str(remaining),
                    "X-RateLimit-Reset": str(retry_after),
                },
            )

    def reset(self, key: str | None = None) -> None:
        """Reset storage keys for test cleanup."""
        self._in_memory.reset(key)
        if self._redis is not None and not isinstance(self._redis, BrokenRedisStorage):
            try:
                self._redis.reset(key)
            except Exception:
                pass


limiter = RateLimiter()


def is_internal_service_call(request: Request) -> bool:
    """Validate internal service-to-service authentication token.

    Note: This exemption is exclusively available to internal compute and prediction routes.
    Public authentication and account lifecycle endpoints do not bypass rate limits.
    """
    token = request.headers.get("X-Internal-Token")
    if not token:
        return False
    expected = (
        os.getenv("AQUACOMPUTE_INTERNAL_TOKEN")
        or os.getenv("INTERNAL_SERVICE_KEY")
        or ""
    ).strip()
    if not expected:
        return False
    return hmac.compare_digest(token.strip().encode("utf-8"), expected.encode("utf-8"))


# ============================================================================
# 5. High-Level Endpoint Rate Limiting Enforcement
# ============================================================================

def enforce_login_rate_limit(request: Request, email: str) -> None:
    """Enforce strict per-IP and per-account rate limits on user login.

    Security guarantees:
    - No internal token bypass (internal services do not authenticate users).
    - Accounts are keyed by SHA-256 hash of normalized email (anti-enumeration).
    - Responses are identical whether the account exists or not.
    """
    client_ip = get_client_ip(request)

    # 1. Per-IP limit: max 10 login attempts per minute
    ip_key = f"login:ip:{client_ip}"
    limiter.enforce(
        key=ip_key,
        limit=int(os.getenv("RATE_LIMIT_LOGIN_IP", "10")),
        window_seconds=60,
        detail="Too many login attempts from this IP address. Please try again later.",
    )

    # 2. Per-account limit: max 5 login attempts per 5 minutes per normalized email
    normalized_email = email.strip().lower()
    account_hash = hashlib.sha256(normalized_email.encode("utf-8")).hexdigest()
    account_key = f"login:account:{account_hash}"
    limiter.enforce(
        key=account_key,
        limit=int(os.getenv("RATE_LIMIT_LOGIN_ACCOUNT", "5")),
        window_seconds=300,
        detail="Too many login attempts for this account. Please try again later.",
    )


def enforce_register_rate_limit(request: Request) -> None:
    """Enforce per-IP limit on registration to prevent automated account creation."""
    client_ip = get_client_ip(request)
    limiter.enforce(
        key=f"register:ip:{client_ip}",
        limit=int(os.getenv("RATE_LIMIT_REGISTER_IP", "5")),
        window_seconds=600,
        detail="Too many registration attempts. Please try again later.",
    )


def enforce_oauth_rate_limit(request: Request, provider: str) -> None:
    """Enforce per-IP limit on OAuth authentication requests."""
    client_ip = get_client_ip(request)
    limiter.enforce(
        key=f"oauth:{provider}:ip:{client_ip}",
        limit=int(os.getenv("RATE_LIMIT_OAUTH_IP", "10")),
        window_seconds=60,
        detail=f"Too many {provider.capitalize()} authentication requests. Please try again later.",
    )


def enforce_oauth_setup_rate_limit(request: Request) -> None:
    """Enforce per-IP limit on OAuth credential setup endpoint."""
    client_ip = get_client_ip(request)
    limiter.enforce(
        key=f"oauth_setup:ip:{client_ip}",
        limit=int(os.getenv("RATE_LIMIT_OAUTH_SETUP_IP", "5")),
        window_seconds=60,
        detail="Too many configuration updates. Please try again later.",
    )


def enforce_chat_rate_limit(request: Request, user_id: int | None) -> None:
    """Enforce chat and LLM generation limits.

    Cross-session attack mitigation:
    - If user is authenticated, limit is keyed on user_id (not session token),
      preventing a user from creating multiple sessions to bypass limits.
    - If user is guest/unauthenticated, limit is keyed on client IP.
    """
    if user_id is not None:
        limiter.enforce(
            key=f"chat:user:{user_id}",
            limit=int(os.getenv("RATE_LIMIT_CHAT_USER", "20")),
            window_seconds=60,
            detail="Chat message rate limit exceeded. Please wait a moment before sending more messages.",
        )
    else:
        client_ip = get_client_ip(request)
        limiter.enforce(
            key=f"chat:guest:ip:{client_ip}",
            limit=int(os.getenv("RATE_LIMIT_CHAT_GUEST", "10")),
            window_seconds=60,
            detail="Guest chat message rate limit exceeded. Please sign in or wait a moment.",
        )


def enforce_predict_rate_limit(request: Request, user_id: int | None) -> None:
    """Enforce limits on compute and prediction simulation endpoints.

    Internal service exemption:
    - Outbound requests from authenticated internal microservices (e.g. backend to prediction engine)
      carrying a valid X-Internal-Token header are permitted to invoke simulations without consuming public quotas.
    """
    if is_internal_service_call(request):
        return

    if user_id is not None:
        limiter.enforce(
            key=f"predict:user:{user_id}",
            limit=int(os.getenv("RATE_LIMIT_PREDICT_USER", "30")),
            window_seconds=60,
            detail="Prediction simulation rate limit exceeded. Please wait a moment.",
        )
    else:
        client_ip = get_client_ip(request)
        limiter.enforce(
            key=f"predict:guest:ip:{client_ip}",
            limit=int(os.getenv("RATE_LIMIT_PREDICT_GUEST", "15")),
            window_seconds=60,
            detail="Prediction simulation rate limit exceeded for guest requests. Please sign in or wait a moment.",
        )


def enforce_analytics_rate_limit(request: Request, user_id: int | None) -> None:
    """Enforce limits on profile analytics query endpoints."""
    if user_id is not None:
        limiter.enforce(
            key=f"analytics:user:{user_id}",
            limit=int(os.getenv("RATE_LIMIT_ANALYTICS_USER", "120")),
            window_seconds=60,
            detail="Analytics query rate limit exceeded. Please wait a moment.",
        )
    else:
        client_ip = get_client_ip(request)
        limiter.enforce(
            key=f"analytics:guest:ip:{client_ip}",
            limit=int(os.getenv("RATE_LIMIT_ANALYTICS_GUEST", "30")),
            window_seconds=60,
            detail="Analytics query rate limit exceeded. Please sign in or wait a moment.",
        )

