import os
import pytest
from fastapi.testclient import TestClient

import db
import llm
from main import app


@pytest.fixture(autouse=True)
def setup_test_db(tmp_path, monkeypatch):
    """Set up an isolated temporary SQLite database for each security test."""
    import rate_limiter
    rate_limiter.limiter.reset()
    db_file = tmp_path / "test_security_aquacompute.db"
    monkeypatch.setenv("DB_PATH", str(db_file))
    monkeypatch.setenv("OAUTH_ENV_PATH", str(tmp_path / "test_oauth.env"))
    for key in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GITHUB_CLIENT_ID", "GITHUB_CLIENT_SECRET"):
        if key in os.environ:
            monkeypatch.setenv(key, os.environ[key])
        else:
            monkeypatch.delenv(key, raising=False)
    monkeypatch.delenv("ALLOW_MOCK_AUTH", raising=False)
    db.init_db()
    yield
    rate_limiter.limiter.reset()


@pytest.fixture
def mock_llm_ask(monkeypatch):
    """Mock the llm.ask function to avoid external API calls during chat tests."""
    def _fake_ask(prompt: str, model_id: str, **kwargs) -> dict:
        return {
            "text": f"AI Response to: {prompt}",
            "input_tokens": 40,
            "output_tokens": 80,
        }
    monkeypatch.setattr(llm, "ask", _fake_ask)
    return _fake_ask


client = TestClient(app)


def _create_user(name: str, email: str, role: str = "user") -> tuple[dict, str]:
    """Helper to create a user and return (user_dict, token)."""
    user = db.create_user(name=name, email=email, password="StrongPassword123!", role=role)
    token = db.create_session(user["id"])
    return user, token


# ============================================================================
# A. OAuth Security Tests
# ============================================================================

def test_oauth_rejects_missing_credential_and_code():
    """Attack: Send OAuth login request without credential or authorization code."""
    # Google OAuth without credential or code
    res_google = client.post("/api/auth/oauth/google", json={"name": "Attacker"})
    assert res_google.status_code == 400
    assert "credential or authorization code" in res_google.json()["detail"]

    # GitHub OAuth without code
    res_github = client.post("/api/auth/oauth/github", json={"name": "Attacker"})
    assert res_github.status_code == 400
    assert "Missing GitHub authorization code" in res_github.json()["detail"]


def test_oauth_rejects_unverified_client_email_impersonation():
    """Attack: Attempt to authenticate as victim@example.com using client-supplied email."""
    # Attempting to supply target victim's email directly to Google endpoint
    res_google = client.post(
        "/api/auth/oauth/google",
        json={"email": "victim_admin@company.com", "name": "Fake Admin"},
    )
    assert res_google.status_code == 400

    # Attempting to supply target victim's email directly to GitHub endpoint
    res_github = client.post(
        "/api/auth/oauth/github",
        json={"email": "victim_admin@company.com", "name": "Fake Admin"},
    )
    assert res_github.status_code == 400


def test_legacy_oauth_endpoint_is_disabled():
    """Attack: Exploit legacy unverified /api/auth/oauth endpoint to register or login."""
    res = client.post(
        "/api/auth/oauth",
        json={"provider": "google", "email": "victim@company.com", "name": "Victim"},
    )
    assert res.status_code == 410
    assert "deprecated and disabled" in res.json()["detail"]


def test_oauth_setup_requires_admin_authorization():
    """Attack: Unauthenticated or non-admin user attempts to overwrite OAuth client secrets."""
    # 1. Unauthenticated attempt
    res_anon = client.post(
        "/api/auth/oauth/setup",
        json={"google_client_id": "evil_id", "google_client_secret": "evil_secret"},
    )
    assert res_anon.status_code == 401

    # 2. Regular user attempt
    _, regular_token = _create_user("Regular User", "user@company.com", role="user")
    res_user = client.post(
        "/api/auth/oauth/setup",
        json={"google_client_id": "evil_id", "google_client_secret": "evil_secret"},
        headers={"Authorization": f"Bearer {regular_token}"},
    )
    assert res_user.status_code == 403
    assert "Administrator privileges required" in res_user.json()["detail"]

    # 3. Legitimate Admin attempt
    _, admin_token = _create_user("Admin User", "admin@company.com", role="admin")
    res_admin = client.post(
        "/api/auth/oauth/setup",
        json={"google_client_id": "valid_client_id.apps.googleusercontent.com"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res_admin.status_code == 200
    assert res_admin.json()["status"] == "ok"


def test_oauth_setup_rejects_crlf_injection():
    """Attack: Admin payload contains newline characters to inject fake environment variables."""
    _, admin_token = _create_user("Admin User", "admin2@company.com", role="admin")
    res_crlf = client.post(
        "/api/auth/oauth/setup",
        json={"google_client_id": "valid_id\nATTACKER_ENV=injected"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res_crlf.status_code == 400
    assert "Invalid character in OAuth credentials" in res_crlf.json()["detail"]


# ============================================================================
# B. Chat Authorization Tests (BOLA / IDOR Prevention)
# ============================================================================

def test_chat_threads_requires_authentication():
    """Attack: Query private chat threads without authentication or with invalid token."""
    # 1. Missing header
    res_anon = client.get("/api/chat/threads")
    assert res_anon.status_code == 401

    # 2. Invalid session token
    res_invalid = client.get(
        "/api/chat/threads",
        headers={"Authorization": "Bearer invalid_nonexistent_token"},
    )
    assert res_invalid.status_code == 401


def test_user_cannot_access_another_users_thread(mock_llm_ask):
    """Attack: User B attempts to read private conversation history of User A."""
    _, token_a = _create_user("Alice", "alice@company.com")
    _, token_b = _create_user("Bob", "bob@company.com")

    # Alice creates a private conversation
    chat_res = client.post(
        "/chat",
        json={"prompt": "Confidential Alice project planning"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert chat_res.status_code == 200
    alice_thread_id = chat_res.json()["conversation_id"]

    # Alice can read her own thread
    alice_read = client.get(
        f"/api/chat/threads/{alice_thread_id}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert alice_read.status_code == 200
    assert len(alice_read.json()["messages"]) == 2

    # Bob attempts to read Alice's thread -> MUST return 404 without leaking thread
    bob_read = client.get(
        f"/api/chat/threads/{alice_thread_id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert bob_read.status_code == 404
    assert bob_read.json()["detail"] == "Thread not found"

    # Anonymous user attempts to read Alice's thread -> MUST return 401
    anon_read = client.get(f"/api/chat/threads/{alice_thread_id}")
    assert anon_read.status_code == 401


def test_user_cannot_delete_another_users_thread(mock_llm_ask):
    """Attack: User B attempts to delete Alice's chat thread."""
    _, token_a = _create_user("Alice", "alice_del@company.com")
    _, token_b = _create_user("Bob", "bob_del@company.com")

    chat_res = client.post(
        "/chat",
        json={"prompt": "Alice's important notes"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    alice_thread_id = chat_res.json()["conversation_id"]

    # Bob attempts to delete Alice's thread
    bob_delete = client.delete(
        f"/api/chat/threads/{alice_thread_id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert bob_delete.status_code == 404
    assert bob_delete.json()["detail"] == "Thread not found"

    # Verify Alice's thread is still intact
    alice_check = client.get(
        f"/api/chat/threads/{alice_thread_id}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert alice_check.status_code == 200


def test_user_cannot_inject_into_another_users_conversation(mock_llm_ask):
    """Attack: User B supplies Alice's conversation_id to append rogue messages."""
    _, token_a = _create_user("Alice", "alice_inject@company.com")
    _, token_b = _create_user("Bob", "bob_inject@company.com")

    chat_res = client.post(
        "/chat",
        json={"prompt": "Alice private conversation"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    alice_thread_id = chat_res.json()["conversation_id"]

    # Bob attempts to post into Alice's thread
    bob_post = client.post(
        "/chat",
        json={"prompt": "Bob malicious injection message", "conversation_id": alice_thread_id},
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert bob_post.status_code == 403
    assert "You do not own this conversation" in bob_post.json()["detail"]

    # Anonymous user attempts to post into Alice's thread
    anon_post = client.post(
        "/chat",
        json={"prompt": "Anonymous injection", "conversation_id": alice_thread_id},
    )
    assert anon_post.status_code == 403


# ============================================================================
# C. Execution History Privacy Tests
# ============================================================================

def test_history_privacy_and_isolation(mock_llm_ask):
    """Attack: Query /history to harvest another user's private prompts and workload data."""
    _, token_a = _create_user("Alice", "alice_hist@company.com")
    _, token_b = _create_user("Bob", "bob_hist@company.com")

    # Alice runs a confidential query
    client.post(
        "/chat",
        json={"prompt": "CONFIDENTIAL_ALICE_SECRET_WORKLOAD"},
        headers={"Authorization": f"Bearer {token_a}"},
    )

    # 1. Unauthenticated /history must NOT contain Alice's private prompt
    anon_hist = client.get("/history")
    assert anon_hist.status_code == 200
    anon_data = anon_hist.json()
    assert len(anon_data["runs"]) == 0
    # Aggregate total requests is preserved
    assert anon_data["totals"]["requests"] == 1

    # 2. Bob's /history must NOT contain Alice's private prompt
    bob_hist = client.get("/history", headers={"Authorization": f"Bearer {token_b}"})
    assert bob_hist.status_code == 200
    bob_data = bob_hist.json()
    assert len(bob_data["runs"]) == 0
    assert not any("CONFIDENTIAL_ALICE_SECRET_WORKLOAD" in str(r) for r in bob_data["runs"])
    # Aggregate total requests is preserved
    assert bob_data["totals"]["requests"] == 1

    # 3. Alice's /history MUST contain her own run
    alice_hist = client.get("/history", headers={"Authorization": f"Bearer {token_a}"})
    assert alice_hist.status_code == 200
    alice_data = alice_hist.json()
    assert len(alice_data["runs"]) == 1
    assert alice_data["runs"][0]["prompt"] == "CONFIDENTIAL_ALICE_SECRET_WORKLOAD"


# ============================================================================
# D. End-to-End Legitimate Flow Verification
# ============================================================================

def test_legitimate_user_lifecycle(mock_llm_ask):
    """Verify that normal registration, login, chat, thread list, thread delete, history, and logout work seamlessly."""
    # 1. Register
    reg_res = client.post(
        "/api/auth/register",
        json={"name": "Carol Danvers", "email": "carol@marvel.com", "password": "SuperSecretPassword123!"},
    )
    assert reg_res.status_code == 200
    carol_token = reg_res.json()["token"]
    headers = {"Authorization": f"Bearer {carol_token}"}

    # 2. Authenticate session
    me_res = client.get("/api/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["user"]["email"] == "carol@marvel.com"

    # 3. Send chat message
    chat_res = client.post(
        "/chat",
        json={"prompt": "Estimate power for 8x H100 running fine-tuning."},
        headers=headers,
    )
    assert chat_res.status_code == 200
    thread_id = chat_res.json()["conversation_id"]

    # 4. View thread list
    threads_res = client.get("/api/chat/threads", headers=headers)
    assert threads_res.status_code == 200
    assert len(threads_res.json()["threads"]) == 1
    assert threads_res.json()["threads"][0]["id"] == thread_id

    # 5. View thread details
    thread_detail = client.get(f"/api/chat/threads/{thread_id}", headers=headers)
    assert thread_detail.status_code == 200
    assert len(thread_detail.json()["messages"]) == 2

    # 6. Delete own thread
    del_res = client.delete(f"/api/chat/threads/{thread_id}", headers=headers)
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True

    # 7. Thread list is now empty
    threads_res2 = client.get("/api/chat/threads", headers=headers)
    assert threads_res2.status_code == 200
    assert len(threads_res2.json()["threads"]) == 0

    # 8. View user's own execution history
    hist_res = client.get("/history", headers=headers)
    assert hist_res.status_code == 200
    assert len(hist_res.json()["runs"]) == 1

    # 9. Logout
    logout_res = client.post("/api/auth/logout", headers=headers)
    assert logout_res.status_code == 200

    # 10. Verify session revoked
    me_revoked = client.get("/api/auth/me", headers=headers)
    assert me_revoked.status_code == 401


# ============================================================================
# E. SQLite Foreign Key Enforcement Tests
# ============================================================================

def test_sqlite_foreign_key_enforcement_on_new_connections():
    """Verify that every new connection created via get_connection() enforces foreign keys."""
    import sqlite3

    # 1. Verify PRAGMA foreign_keys is ON on newly created connections
    with db.get_connection() as conn:
        fk_status = conn.execute("PRAGMA foreign_keys").fetchone()[0]
        assert fk_status == 1, "Foreign key enforcement is not enabled on new connections!"

    # 2. Attempt to insert a session for a nonexistent user -> Must raise IntegrityError
    with pytest.raises(sqlite3.IntegrityError):
        with db.get_connection() as conn:
            conn.execute(
                "INSERT INTO sessions (token, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
                ("orphan_token", 999999, "2099-01-01", "2099-01-01"),
            )

    # 3. Attempt to insert a chat thread for a nonexistent user -> Must raise IntegrityError
    with pytest.raises(sqlite3.IntegrityError):
        with db.get_connection() as conn:
            conn.execute(
                "INSERT INTO chat_threads (id, user_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                ("orphan_thread", 999999, "Orphan Thread", "2099-01-01", "2099-01-01"),
            )

    # 4. Attempt to insert a chat message for a nonexistent thread -> Must raise IntegrityError
    with pytest.raises(sqlite3.IntegrityError):
        with db.get_connection() as conn:
            conn.execute(
                "INSERT INTO chat_messages (thread_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                ("nonexistent_thread_id", "user", "Hello orphaned message", "2099-01-01"),
            )


def test_sqlite_cascade_delete_enforcement():
    """Verify that deleting a user cascades and deletes associated sessions, threads, and messages."""
    user = db.create_user(name="Cascade Test", email="cascade@test.com", password="Password123!")
    user_id = user["id"]

    token = db.create_session(user_id)
    thread = db.create_chat_thread(title="Cascade Thread", user_id=user_id)
    thread_id = thread["id"]
    msg = db.save_chat_message(thread_id, "user", "Message to cascade delete")

    # Verify records exist
    with db.get_connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM sessions WHERE token = ?", (token,)).fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM chat_threads WHERE id = ?", (thread_id,)).fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM chat_messages WHERE thread_id = ?", (thread_id,)).fetchone()[0] == 1

    # Delete the user
    with db.get_connection() as conn:
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))

    # Verify foreign key cascade deleted child records
    with db.get_connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM sessions WHERE token = ?", (token,)).fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM chat_threads WHERE id = ?", (thread_id,)).fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM chat_messages WHERE thread_id = ?", (thread_id,)).fetchone()[0] == 0


# ============================================================================
# F. Prediction Engine Service Authentication Tests
# ============================================================================

def test_prediction_engine_auth_rejects_missing_and_invalid_tokens(monkeypatch):
    """Verify that prediction engine authentication rejects missing and invalid tokens with 401."""
    import sys
    from pathlib import Path
    pred_dir = Path(__file__).resolve().parent.parent.parent / "teammate-predicting-engine"
    sys.path.insert(0, str(pred_dir))
    from app.auth import verify_internal_token
    from app.errors import AquaComputeError
    from starlette.requests import Request

    monkeypatch.setenv("AQUACOMPUTE_INTERNAL_TOKEN", "super-secret-internal-key-42")

    # 1. Missing token
    scope = {"type": "http", "method": "POST", "path": "/api/v1/predict/gpu-power", "headers": []}
    req = Request(scope)
    with pytest.raises(AquaComputeError) as exc_missing:
        verify_internal_token(req, x_internal_token=None)
    assert exc_missing.value.status_code == 401
    assert "Missing X-Internal-Token header" in exc_missing.value.message

    # 2. Invalid token
    with pytest.raises(AquaComputeError) as exc_invalid:
        verify_internal_token(req, x_internal_token="wrong-attacker-token")
    assert exc_invalid.value.status_code == 401
    assert "Invalid X-Internal-Token" in exc_invalid.value.message

    # 3. Valid token
    verified = verify_internal_token(req, x_internal_token="super-secret-internal-key-42")
    assert verified == "super-secret-internal-key-42"


def test_prediction_engine_auth_fails_securely_in_production(monkeypatch):
    """Verify that in production mode, if the shared secret is missing, it fails securely with 500."""
    import sys
    from pathlib import Path
    pred_dir = Path(__file__).resolve().parent.parent.parent / "teammate-predicting-engine"
    sys.path.insert(0, str(pred_dir))
    from app.auth import verify_internal_token
    from app.errors import AquaComputeError
    from starlette.requests import Request

    monkeypatch.setenv("AQUACOMPUTE_ENV", "production")
    monkeypatch.delenv("AQUACOMPUTE_INTERNAL_TOKEN", raising=False)
    monkeypatch.delenv("INTERNAL_SERVICE_KEY", raising=False)

    scope = {"type": "http", "method": "POST", "path": "/api/v1/predict/gpu-power", "headers": []}
    req = Request(scope)

    with pytest.raises(AquaComputeError) as exc:
        verify_internal_token(req, x_internal_token="any-token")
    assert exc.value.status_code == 500
    assert exc.value.code == "SECURITY_CONFIG_ERROR"
    assert "missing in production environment" in exc.value.message


def test_prediction_engine_client_attaches_internal_header(monkeypatch):
    """Verify that PredictionEngineClient correctly configures and attaches X-Internal-Token."""
    from prediction_client import PredictionEngineClient

    monkeypatch.setenv("AQUACOMPUTE_INTERNAL_TOKEN", "client-test-token-999")
    monkeypatch.setenv("PREDICTION_ENGINE_URL", "http://127.0.0.1:8001")

    client_inst = PredictionEngineClient()
    headers = client_inst.headers
    assert headers["X-Internal-Token"] == "client-test-token-999"
    assert headers["Content-Type"] == "application/json"
    assert client_inst.base_url == "http://127.0.0.1:8001"


def test_all_protected_prediction_routes_enforce_auth(monkeypatch):
    """Verify that every sensitive prediction route rejects requests without X-Internal-Token while health remains accessible."""
    import sys
    from pathlib import Path
    pred_dir = Path(__file__).resolve().parent.parent.parent / "teammate-predicting-engine"
    sys.path.insert(0, str(pred_dir))
    from unittest.mock import MagicMock
    for mod in ("pyogrio", "geopandas", "joblib", "pyproj", "shapely", "shapely.geometry", "sklearn"):
        if mod not in sys.modules:
            sys.modules[mod] = MagicMock()
    from fastapi import FastAPI
    from fastapi.responses import JSONResponse
    from app.api.v1.router import api_v1_router
    from app.errors import AquaComputeError

    monkeypatch.setenv("AQUACOMPUTE_INTERNAL_TOKEN", "valid-shared-token-12345")

    engine_app = FastAPI()
    @engine_app.middleware("http")
    async def _add_req_id(request, call_next):
        request.state.request_id = "test-req-id"
        return await call_next(request)

    @engine_app.exception_handler(AquaComputeError)
    async def _handle(request, exc):
        return JSONResponse(status_code=exc.status_code, content={"code": exc.code, "detail": exc.message})

    engine_app.include_router(api_v1_router)
    t_client = TestClient(engine_app, raise_server_exceptions=False)

    # 1. Health check must remain accessible without token
    # Mock services on app.state for health check
    from unittest.mock import MagicMock
    engine_app.state.prediction_service = MagicMock(is_ready=True)
    engine_app.state.prediction_service.get_model_options.return_value = {
        "hardware": [],
        "supported_combinations": [],
        "tasks": [],
    }
    engine_app.state.water_service = MagicMock(is_ready=True)
    engine_app.state.aware_service = MagicMock(is_ready=True)
    engine_app.state.router_client = MagicMock(mode="mock")

    health_res = t_client.get("/api/v1/health")
    assert health_res.status_code == 200
    assert health_res.json()["status"] == "ok"

    # 2. Sensitive endpoints MUST reject missing tokens with 401
    protected_endpoints = [
        ("GET", "/api/v1/model/options", None),
        ("GET", "/api/v1/model/info", None),
        ("POST", "/api/v1/predict/gpu-power", {}),
        ("POST", "/api/v1/estimate/gpu-energy", {}),
        ("GET", "/api/v1/water/scenarios", None),
        ("POST", "/api/v1/water/account", {}),
        ("POST", "/api/v1/aware/lookup", {}),
        ("POST", "/api/v1/aware/characterize", {}),
        ("POST", "/api/v1/router/route", {}),
        ("POST", "/api/v1/analysis/combined", {}),
    ]

    for method, path, payload in protected_endpoints:
        # A. Missing token -> 401
        if method == "GET":
            res_no_token = t_client.get(path)
        else:
            res_no_token = t_client.post(path, json=payload)
        assert res_no_token.status_code == 401, f"{path} did not reject missing token (got {res_no_token.status_code})"
        assert "Missing X-Internal-Token" in res_no_token.text

        # B. Wrong token -> 401
        headers_wrong = {"X-Internal-Token": "attacker-wrong-token"}
        if method == "GET":
            res_wrong = t_client.get(path, headers=headers_wrong)
        else:
            res_wrong = t_client.post(path, json=payload, headers=headers_wrong)
        assert res_wrong.status_code == 401, f"{path} did not reject invalid token (got {res_wrong.status_code})"
        assert "Invalid X-Internal-Token" in res_wrong.text

        # C. Valid token -> Passes authentication check (does NOT return 401)
        headers_valid = {"X-Internal-Token": "valid-shared-token-12345"}
        if method == "GET":
            res_valid = t_client.get(path, headers=headers_valid)
        else:
            res_valid = t_client.post(path, json=payload, headers=headers_valid)
        assert res_valid.status_code != 401, f"{path} incorrectly rejected valid token with 401"


