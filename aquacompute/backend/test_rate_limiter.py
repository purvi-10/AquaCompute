"""Automated security test suite for Stage 2A & 2A.1: Rate Limiting & Brute-Force Protection."""

import ipaddress
import logging
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import MagicMock

import fakeredis
import pytest
from fastapi.testclient import TestClient

import db
import llm
import rate_limiter
from main import app


@pytest.fixture(autouse=True)
def setup_test_env(tmp_path, monkeypatch):
    """Set up an isolated database and reset rate limiter state before each test."""
    db_file = tmp_path / "test_ratelimit.db"
    monkeypatch.setenv("DB_PATH", str(db_file))
    monkeypatch.setenv("AQUACOMPUTE_INTERNAL_TOKEN", "test-internal-token-secret")
    monkeypatch.delenv("RATE_LIMIT_DEGRADED_MODE", raising=False)
    monkeypatch.delenv("AQUACOMPUTE_ENV", raising=False)
    monkeypatch.delenv("ENV", raising=False)
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.delenv("AQUACOMPUTE_REDIS_URL", raising=False)
    monkeypatch.delenv("TRUSTED_PROXIES", raising=False)
    rate_limiter.limiter.reset()
    db.init_db()
    yield
    rate_limiter.limiter.reset()


@pytest.fixture
def mock_llm_ask(monkeypatch):
    """Mock the llm.ask function to avoid external API calls."""
    def _fake_ask(prompt: str, model_id: str, **kwargs) -> dict:
        return {
            "text": f"AI response to {prompt}",
            "input_tokens": 50,
            "output_tokens": 100,
        }
    monkeypatch.setattr(llm, "ask", _fake_ask)
    return _fake_ask


client = TestClient(app)


# ============================================================================
# 1. Login Brute-Force & Rate Limiting Tests
# ============================================================================

def test_login_under_rate_limit():
    """Verify legitimate login attempts below the limit succeed normally."""
    db.create_user(name="Alice", email="alice@test.com", password="Password123!")
    res = client.post("/api/auth/login", json={"email": "alice@test.com", "password": "Password123!"})
    assert res.status_code == 200
    assert "token" in res.json()


def test_login_exceeding_per_account_limit_triggers_429(monkeypatch):
    """Verify that multiple failed login attempts on the same email trigger HTTP 429."""
    monkeypatch.setenv("RATE_LIMIT_LOGIN_ACCOUNT", "3")
    db.create_user(name="Bob", email="bob@test.com", password="Password123!")

    # 3 attempts allowed
    for _ in range(3):
        res = client.post("/api/auth/login", json={"email": "bob@test.com", "password": "WrongPassword"})
        assert res.status_code == 401

    # 4th attempt must be rejected with 429
    res_blocked = client.post("/api/auth/login", json={"email": "bob@test.com", "password": "WrongPassword"})
    assert res_blocked.status_code == 429
    assert "Retry-After" in res_blocked.headers
    assert "Too many login attempts for this account" in res_blocked.json()["detail"]


def test_login_anti_enumeration_returns_same_response_for_nonexistent_email(monkeypatch):
    """Verify that brute-forcing a non-existent email triggers the exact same 429 response without leaking existence."""
    monkeypatch.setenv("RATE_LIMIT_LOGIN_ACCOUNT", "3")

    # 3 attempts for non-existent email
    for _ in range(3):
        res = client.post("/api/auth/login", json={"email": "ghost@nonexistent.com", "password": "RandomPassword"})
        assert res.status_code == 401
        assert res.json()["detail"] == "Invalid email or password."

    # 4th attempt receives 429
    res_blocked = client.post("/api/auth/login", json={"email": "ghost@nonexistent.com", "password": "RandomPassword"})
    assert res_blocked.status_code == 429
    assert res_blocked.json()["detail"] == "Too many login attempts for this account. Please try again later."


def test_login_per_ip_limit_blocks_across_different_emails(monkeypatch):
    """Verify that a single IP brute-forcing many different emails triggers the per-IP limit."""
    monkeypatch.setenv("RATE_LIMIT_LOGIN_IP", "4")
    monkeypatch.setenv("RATE_LIMIT_LOGIN_ACCOUNT", "10")

    for i in range(4):
        res = client.post("/api/auth/login", json={"email": f"victim{i}@test.com", "password": "WrongPassword"})
        assert res.status_code == 401

    # 5th attempt from same IP is blocked by per-IP limit
    res_blocked = client.post("/api/auth/login", json={"email": "victim5@test.com", "password": "WrongPassword"})
    assert res_blocked.status_code == 429
    assert "Too many login attempts from this IP address" in res_blocked.json()["detail"]


# ============================================================================
# 2. Registration Rate Limiting Tests
# ============================================================================

def test_registration_rate_limiting(monkeypatch):
    """Verify that automated registration attempts from the same IP trigger HTTP 429."""
    monkeypatch.setenv("RATE_LIMIT_REGISTER_IP", "2")

    res1 = client.post("/api/auth/register", json={"name": "U1", "email": "u1@test.com", "password": "Password123!"})
    assert res1.status_code == 200

    res2 = client.post("/api/auth/register", json={"name": "U2", "email": "u2@test.com", "password": "Password123!"})
    assert res2.status_code == 200

    # 3rd registration must be blocked
    res3 = client.post("/api/auth/register", json={"name": "U3", "email": "u3@test.com", "password": "Password123!"})
    assert res3.status_code == 429
    assert "Retry-After" in res3.headers
    assert "Too many registration attempts" in res3.json()["detail"]


# ============================================================================
# 3. OAuth Rate Limiting Tests
# ============================================================================

def test_oauth_rate_limiting(monkeypatch):
    """Verify that excessive OAuth requests trigger HTTP 429."""
    monkeypatch.setenv("RATE_LIMIT_OAUTH_IP", "2")

    # 2 requests
    client.post("/api/auth/oauth/google", json={"credential": "invalid-token-1"})
    client.post("/api/auth/oauth/google", json={"credential": "invalid-token-2"})

    # 3rd request blocked
    res = client.post("/api/auth/oauth/google", json={"credential": "invalid-token-3"})
    assert res.status_code == 429
    assert "Too many Google authentication requests" in res.json()["detail"]


# ============================================================================
# 4. Chat & LLM Multi-Session Bypass Prevention Tests
# ============================================================================

def test_chat_rate_limiting_guest(mock_llm_ask, monkeypatch):
    """Verify that guest chat requests are rate-limited per IP."""
    monkeypatch.setenv("RATE_LIMIT_CHAT_GUEST", "2")

    res1 = client.post("/chat", json={"prompt": "Hello 1"})
    assert res1.status_code == 200

    res2 = client.post("/chat", json={"prompt": "Hello 2"})
    assert res2.status_code == 200

    res3 = client.post("/chat", json={"prompt": "Hello 3"})
    assert res3.status_code == 429
    assert "Guest chat message rate limit exceeded" in res3.json()["detail"]


def test_chat_multi_session_bypass_prevention(mock_llm_ask, monkeypatch):
    """Verify that a user cannot bypass chat rate limits by creating multiple sessions."""
    monkeypatch.setenv("RATE_LIMIT_CHAT_USER", "2")

    user = db.create_user("Charlie", "charlie@test.com", "Password123!")
    # Session 1 for user Charlie
    token1 = db.create_session(user["id"])
    # Session 2 for the SAME user Charlie
    token2 = db.create_session(user["id"])

    # 1 request using Session 1
    res1 = client.post("/chat", json={"prompt": "Msg 1"}, headers={"Authorization": f"Bearer {token1}"})
    assert res1.status_code == 200

    # 1 request using Session 2
    res2 = client.post("/chat", json={"prompt": "Msg 2"}, headers={"Authorization": f"Bearer {token2}"})
    assert res2.status_code == 200

    # 3rd request using Session 1 -> Must be BLOCKED because limit is keyed by user_id!
    res3 = client.post("/chat", json={"prompt": "Msg 3"}, headers={"Authorization": f"Bearer {token1}"})
    assert res3.status_code == 429
    assert "Chat message rate limit exceeded" in res3.json()["detail"]

    # 4th request using Session 2 -> ALSO BLOCKED
    res4 = client.post("/chat", json={"prompt": "Msg 4"}, headers={"Authorization": f"Bearer {token2}"})
    assert res4.status_code == 429


# ============================================================================
# 5. Independent IPs and Users Isolation Tests
# ============================================================================

def test_independent_users_have_isolated_limits(mock_llm_ask, monkeypatch):
    """Verify User A hitting their limit does NOT block User B."""
    monkeypatch.setenv("RATE_LIMIT_CHAT_USER", "1")

    u1 = db.create_user("User 1", "u1@test.com", "Password123!")
    t1 = db.create_session(u1["id"])

    u2 = db.create_user("User 2", "u2@test.com", "Password123!")
    t2 = db.create_session(u2["id"])

    # User 1 uses their allowance
    assert client.post("/chat", json={"prompt": "Hi"}, headers={"Authorization": f"Bearer {t1}"}).status_code == 200
    # User 1 is blocked
    assert client.post("/chat", json={"prompt": "Hi"}, headers={"Authorization": f"Bearer {t1}"}).status_code == 429

    # User 2 is completely unaffected!
    assert client.post("/chat", json={"prompt": "Hi"}, headers={"Authorization": f"Bearer {t2}"}).status_code == 200


# ============================================================================
# 6. Service-to-Service Internal Bypass Tests
# ============================================================================

def test_internal_service_call_bypasses_predict_limits(monkeypatch):
    """Verify that internal service calls with valid X-Internal-Token bypass prediction limits."""
    monkeypatch.setenv("RATE_LIMIT_PREDICT_GUEST", "1")
    monkeypatch.setenv("AQUACOMPUTE_INTERNAL_TOKEN", "trusted-engine-key-999")

    # 1st call
    res1 = client.post(
        "/api/predict",
        json={"workloadType": "LLM Inference"},
        headers={"X-Internal-Token": "trusted-engine-key-999"},
    )
    assert res1.status_code == 200

    # 2nd call with internal token: allowed even though limit is 1!
    res2 = client.post(
        "/api/predict",
        json={"workloadType": "LLM Inference"},
        headers={"X-Internal-Token": "trusted-engine-key-999"},
    )
    assert res2.status_code == 200

    # 3rd call WITHOUT internal token: succeeds as the 1 allowed guest request
    res3 = client.post(
        "/api/predict",
        json={"workloadType": "LLM Inference"},
    )
    assert res3.status_code == 200

    # 4th call WITHOUT internal token: blocked by guest limit (exceeds limit 1)!
    res4 = client.post(
        "/api/predict",
        json={"workloadType": "LLM Inference"},
    )
    assert res4.status_code == 429
    assert "Prediction simulation rate limit exceeded" in res4.json()["detail"]


def test_internal_token_does_not_bypass_authentication_rate_limits(monkeypatch):
    """TASK 4: Verify that sending a valid internal token does NOT bypass login, registration or OAuth rate limits."""
    monkeypatch.setenv("RATE_LIMIT_LOGIN_ACCOUNT", "2")
    monkeypatch.setenv("RATE_LIMIT_REGISTER_IP", "1")
    monkeypatch.setenv("AQUACOMPUTE_INTERNAL_TOKEN", "trusted-engine-key-999")
    internal_header = {"X-Internal-Token": "trusted-engine-key-999"}

    db.create_user(name="AuthTarget", email="target@test.com", password="Password123!")

    # 1. Login with internal token: still throttled after 2 attempts
    client.post("/api/auth/login", json={"email": "target@test.com", "password": "bad"}, headers=internal_header)
    client.post("/api/auth/login", json={"email": "target@test.com", "password": "bad"}, headers=internal_header)
    res_login = client.post("/api/auth/login", json={"email": "target@test.com", "password": "bad"}, headers=internal_header)
    assert res_login.status_code == 429
    assert "Too many login attempts for this account" in res_login.json()["detail"]

    # 2. Registration with internal token: still throttled after 1 attempt
    res_reg1 = client.post("/api/auth/register", json={"name": "R1", "email": "r1@test.com", "password": "Password123!"}, headers=internal_header)
    assert res_reg1.status_code == 200
    res_reg2 = client.post("/api/auth/register", json={"name": "R2", "email": "r2@test.com", "password": "Password123!"}, headers=internal_header)
    assert res_reg2.status_code == 429


# ============================================================================
# 7. Redis Atomic Lua Script Tests (TASK 1)
# ============================================================================

def test_redis_atomic_lua_sequential_requests():
    """Verify that RedisSlidingWindowStorage handles sequential requests and accurately counts remaining quota."""
    fake_r = fakeredis.FakeRedis()
    storage = rate_limiter.RedisSlidingWindowStorage(fake_r)

    # 3 requests allowed with limit=3
    allowed1, rem1, retry1 = storage.is_allowed("test-seq", limit=3, window_seconds=60)
    assert allowed1 is True
    assert rem1 == 2
    assert retry1 == 0

    allowed2, rem2, retry2 = storage.is_allowed("test-seq", limit=3, window_seconds=60)
    assert allowed2 is True
    assert rem2 == 1
    assert retry2 == 0

    allowed3, rem3, retry3 = storage.is_allowed("test-seq", limit=3, window_seconds=60)
    assert allowed3 is True
    assert rem3 == 0
    assert retry3 == 0

    # 4th request must be rejected
    allowed4, rem4, retry4 = storage.is_allowed("test-seq", limit=3, window_seconds=60)
    assert allowed4 is False
    assert rem4 == 0
    assert retry4 > 0


def test_redis_atomic_lua_unique_members_and_expiration():
    """Verify that every request receives a unique member and key expiration is set."""
    fake_r = fakeredis.FakeRedis()
    storage = rate_limiter.RedisSlidingWindowStorage(fake_r)

    storage.is_allowed("test-members", limit=5, window_seconds=30)
    storage.is_allowed("test-members", limit=5, window_seconds=30)

    redis_key = "ratelimit:test-members"
    card = fake_r.zcard(redis_key)
    assert card == 2

    # Check key expiration
    ttl = fake_r.ttl(redis_key)
    assert 25 <= ttl <= 35


def test_redis_atomic_lua_concurrency():
    """Verify atomic execution: simultaneous concurrent threads against Redis strictly enforce limit."""
    fake_r = fakeredis.FakeRedis()
    storage = rate_limiter.RedisSlidingWindowStorage(fake_r)

    LIMIT = 10
    TOTAL_CONCURRENT = 30

    def worker(i):
        return storage.is_allowed("test-concurrent-lua", limit=LIMIT, window_seconds=60)

    with ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(worker, range(TOTAL_CONCURRENT)))

    allowed_count = sum(1 for r in results if r[0] is True)
    denied_count = sum(1 for r in results if r[0] is False)

    assert allowed_count == LIMIT, f"Atomic Lua allowed {allowed_count} instead of {LIMIT}"
    assert denied_count == (TOTAL_CONCURRENT - LIMIT)


# ============================================================================
# 8. Production Failure Policy Tests (TASK 2)
# ============================================================================

def test_degraded_mode_validation_rejects_invalid(monkeypatch):
    """Verify that invalid RATE_LIMIT_DEGRADED_MODE configurations are rejected with ValueError."""
    monkeypatch.setenv("RATE_LIMIT_DEGRADED_MODE", "invalid_mode_xyz")
    with pytest.raises(ValueError) as exc:
        rate_limiter.get_degraded_mode()
    assert "Invalid RATE_LIMIT_DEGRADED_MODE" in str(exc.value)


def test_degraded_mode_production_defaults_to_fail_closed(monkeypatch):
    """Verify that in production environment, failure mode defaults to fail_closed."""
    monkeypatch.delenv("RATE_LIMIT_DEGRADED_MODE", raising=False)
    monkeypatch.setenv("AQUACOMPUTE_ENV", "production")
    assert rate_limiter.get_degraded_mode() == "fail_closed"

    monkeypatch.delenv("AQUACOMPUTE_ENV", raising=False)
    monkeypatch.setenv("ENVIRONMENT", "production")
    assert rate_limiter.get_degraded_mode() == "fail_closed"


def test_production_missing_redis_url_fails_closed(monkeypatch):
    """Verify that in production without REDIS_URL, rate limiting fails closed with HTTP 503 rather than silent in-memory fallback."""
    monkeypatch.delenv("RATE_LIMIT_DEGRADED_MODE", raising=False)
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.delenv("AQUACOMPUTE_REDIS_URL", raising=False)

    rl = rate_limiter.RateLimiter()
    assert isinstance(rl._redis, rate_limiter.BrokenRedisStorage)

    with pytest.raises(rate_limiter.HTTPException) as exc:
        rl.enforce("test-production-key", limit=5, window_seconds=60)
    assert exc.value.status_code == 503
    assert "Rate limit storage service unavailable" in exc.value.detail


def test_production_unreachable_redis_url_fails_closed(monkeypatch):
    """Verify that in production with an unreachable REDIS_URL, RateLimiter fails closed with HTTP 503."""
    monkeypatch.delenv("RATE_LIMIT_DEGRADED_MODE", raising=False)
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:59999/0")

    rl = rate_limiter.RateLimiter()
    assert isinstance(rl._redis, rate_limiter.BrokenRedisStorage)

    with pytest.raises(rate_limiter.HTTPException) as exc:
        rl.enforce("test-unreachable-redis-key", limit=5, window_seconds=60)
    assert exc.value.status_code == 503


def test_development_missing_redis_url_retains_in_memory_fallback(monkeypatch):
    """Verify that in development mode without REDIS_URL, RateLimiter safely uses in-memory storage."""
    monkeypatch.delenv("RATE_LIMIT_DEGRADED_MODE", raising=False)
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("AQUACOMPUTE_ENV", raising=False)
    monkeypatch.delenv("REDIS_URL", raising=False)

    rl = rate_limiter.RateLimiter()
    assert rl._redis is None

    allowed, remaining, _ = rl.check("dev-key", limit=2, window_seconds=60)
    assert allowed is True
    assert remaining == 1


def test_db_get_connection_creates_parent_directory(tmp_path, monkeypatch):
    """Verify that get_connection() automatically creates non-existent parent directories for DB_PATH."""
    nested_dir = tmp_path / "deep" / "nested" / "disk"
    target_db = nested_dir / "aquacompute.db"
    assert not nested_dir.exists()

    monkeypatch.setenv("DB_PATH", str(target_db))
    conn = db.get_connection()
    conn.close()

    assert nested_dir.exists()
    assert target_db.exists()


def test_fail_closed_mode_raises_503_when_redis_fails(monkeypatch):
    """Verify that when RATE_LIMIT_DEGRADED_MODE=fail_closed, Redis failure returns HTTP 503."""
    monkeypatch.setenv("RATE_LIMIT_DEGRADED_MODE", "fail_closed")

    broken_redis = MagicMock()
    broken_redis.register_script.side_effect = Exception("Redis cluster unavailable")
    broken_redis.eval.side_effect = Exception("Redis cluster unavailable")

    rl = rate_limiter.RateLimiter()
    rl._redis = rate_limiter.RedisSlidingWindowStorage(broken_redis)

    with pytest.raises(rate_limiter.HTTPException) as exc:
        rl.enforce("some-key", limit=5, window_seconds=60)
    assert exc.value.status_code == 503
    assert "Rate limit storage service unavailable" in exc.value.detail
    assert "Retry-After" in exc.value.headers


def test_degrade_mode_falls_back_to_in_memory_when_redis_fails(monkeypatch):
    """Verify that when RATE_LIMIT_DEGRADED_MODE=degrade, Redis failure falls back to in-memory."""
    monkeypatch.setenv("RATE_LIMIT_DEGRADED_MODE", "degrade")

    broken_redis = MagicMock()
    broken_redis.register_script.side_effect = Exception("Redis network split")
    broken_redis.eval.side_effect = Exception("Redis network split")

    rl = rate_limiter.RateLimiter()
    rl._redis = rate_limiter.RedisSlidingWindowStorage(broken_redis)

    # First hit succeeds in in-memory storage
    allowed, remaining, _ = rl.check("fallback-key", limit=2, window_seconds=60)
    assert allowed is True
    assert remaining == 1

    # Second hit succeeds
    allowed2, remaining2, _ = rl.check("fallback-key", limit=2, window_seconds=60)
    assert allowed2 is True
    assert remaining2 == 0

    # Third hit rejected by in-memory limit
    allowed3, _, _ = rl.check("fallback-key", limit=2, window_seconds=60)
    assert allowed3 is False


# ============================================================================
# 9. Redis URL Secret Redaction Tests (TASK 3)
# ============================================================================

def test_redis_url_sanitization():
    """Verify that credentials in Redis URLs are masked."""
    assert rate_limiter.sanitize_redis_url("redis://:MySecretPassword@localhost:6379/0") == "redis://:***@localhost:6379/0"
    assert rate_limiter.sanitize_redis_url("redis://admin:SuperSecret@10.0.0.5:6379/1") == "redis://admin:***@10.0.0.5:6379/1"
    assert rate_limiter.sanitize_redis_url("rediss://:Token123@secure.redis.net:6380/0") == "rediss://:***@secure.redis.net:6380/0"
    assert rate_limiter.sanitize_redis_url("redis://127.0.0.1:6379/0") == "redis://127.0.0.1:6379/0"


def test_redis_connection_logging_does_not_leak_password(caplog, monkeypatch):
    """Verify that connecting to or failing to connect to a Redis URL with password never logs the secret."""
    sensitive_url = "redis://:SuperSecretPassword123@127.0.0.1:6379/0"
    monkeypatch.setenv("REDIS_URL", sensitive_url)
    monkeypatch.setenv("RATE_LIMIT_DEGRADED_MODE", "degrade")

    with caplog.at_level(logging.INFO):
        rl = rate_limiter.RateLimiter()

    # The plaintext secret password MUST NOT appear in any captured log message
    assert "SuperSecretPassword123" not in caplog.text


# ============================================================================
# 10. Trusted Proxy CIDR Tests (TASK 5)
# ============================================================================

def test_trusted_proxy_cidr_parsing():
    """Verify that exact IPv4/IPv6 and CIDR ranges parse properly."""
    nets = rate_limiter.parse_trusted_proxies("127.0.0.1, 10.0.0.0/8, ::1, fd00::/8")
    assert len(nets) == 4
    assert ipaddress.ip_network("127.0.0.1/32") in nets
    assert ipaddress.ip_network("10.0.0.0/8") in nets
    assert ipaddress.ip_network("::1/128") in nets
    assert ipaddress.ip_network("fd00::/8") in nets


def test_trusted_proxy_invalid_cidr_raises_value_error():
    """Verify that invalid TRUSTED_PROXIES entries raise a clear ValueError."""
    with pytest.raises(ValueError) as exc:
        rate_limiter.parse_trusted_proxies("10.0.0.1, invalid_subnet/999")
    assert "Invalid TRUSTED_PROXIES entry" in str(exc.value)


def test_trusted_proxy_ipv4_cidr_resolution(monkeypatch):
    """Verify that upstream reverse-proxies inside an IPv4 CIDR range are trusted and client IP is resolved."""
    monkeypatch.setenv("TRUSTED_PROXIES", "10.0.0.0/8, 172.16.0.0/12")
    from starlette.requests import Request

    # Peer is 10.50.1.20 (inside 10.0.0.0/8 trusted CIDR)
    scope = {
        "type": "http",
        "client": ("10.50.1.20", 54321),
        "headers": [(b"x-forwarded-for", b"203.0.113.88, 172.16.5.1")],
    }
    req = Request(scope)
    # Rightmost untrusted IP is 203.0.113.88 (since 172.16.5.1 is also trusted)
    assert rate_limiter.get_client_ip(req) == "203.0.113.88"


def test_trusted_proxy_ipv6_cidr_resolution(monkeypatch):
    """Verify that upstream reverse-proxies inside an IPv6 CIDR range are trusted."""
    monkeypatch.setenv("TRUSTED_PROXIES", "fd00::/8, ::1")
    from starlette.requests import Request

    # Peer is fd00:abcd::1 (inside fd00::/8)
    scope = {
        "type": "http",
        "client": ("fd00:abcd::1", 54321),
        "headers": [(b"x-forwarded-for", b"2001:db8::99")],
    }
    req = Request(scope)
    assert rate_limiter.get_client_ip(req) == "2001:db8::99"


def test_spoofed_forwarded_for_from_untrusted_peer_is_rejected(monkeypatch):
    """Verify that an untrusted direct peer cannot spoof X-Forwarded-For."""
    monkeypatch.setenv("TRUSTED_PROXIES", "10.0.0.0/8")
    from starlette.requests import Request

    # Direct socket connection is 198.51.100.4 (NOT in 10.0.0.0/8)
    scope = {
        "type": "http",
        "client": ("198.51.100.4", 54321),
        "headers": [(b"x-forwarded-for", b"1.1.1.1, 8.8.8.8")],
    }
    req = Request(scope)
    # Must use direct socket IP 198.51.100.4 and ignore spoofed headers
    assert rate_limiter.get_client_ip(req) == "198.51.100.4"
