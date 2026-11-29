import time
import pytest
from fastapi.testclient import TestClient
import httpx

import db
from main import app
import rate_limiter

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_test_db(tmp_path, monkeypatch):
    """Set up an isolated temporary SQLite database and clear rate limits for each test."""
    rate_limiter.limiter.reset()
    db_file = tmp_path / "test_oauth.db"
    monkeypatch.setenv("DB_PATH", str(db_file))
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-google-client-id-123.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test-google-client-secret-xyz")
    db.init_db()
    yield
    rate_limiter.limiter.reset()


def test_oauth_config_does_not_leak_secret(monkeypatch):
    """Verify that /api/auth/oauth/config returns client_id and enabled flag, but never leaks secret."""
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-google-client-id-123.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "super-secret-key-that-must-never-leak")
    res = client.get("/api/auth/oauth/config")
    assert res.status_code == 200
    data = res.json()
    assert data["google"]["enabled"] is True
    assert data["google"]["client_id"] == "test-google-client-id-123.apps.googleusercontent.com"
    # Ensure client secret is nowhere in response JSON or stringified body
    assert "super-secret-key-that-must-never-leak" not in res.text
    assert "client_secret" not in data["google"]


def test_google_oauth_missing_params_rejected():
    """Verify that empty requests without code or credential are rejected with 400."""
    res = client.post("/api/auth/oauth/google", json={})
    assert res.status_code == 400
    assert "Missing Google credential or authorization code" in res.json()["detail"]


def test_google_id_token_audience_mismatch(monkeypatch):
    """Verify that Google ID tokens for a different client ID are rejected."""
    class FakeResponse:
        status_code = 200
        def json(self):
            return {
                "iss": "accounts.google.com",
                "aud": "rogue-client-id.apps.googleusercontent.com",
                "exp": str(int(time.time()) + 3600),
                "email": "user@example.com",
                "email_verified": True,
                "name": "Jane Doe",
            }

    def fake_get(url, **kwargs):
        return FakeResponse()

    monkeypatch.setattr(httpx.Client, "get", lambda self, url, **kwargs: fake_get(url, **kwargs))
    res = client.post("/api/auth/oauth/google", json={"credential": "mock_id_token"})
    assert res.status_code == 400
    assert "audience mismatch" in res.json()["detail"].lower()


def test_google_id_token_invalid_issuer(monkeypatch):
    """Verify that Google ID tokens with an untrusted issuer are rejected."""
    class FakeResponse:
        status_code = 200
        def json(self):
            return {
                "iss": "https://malicious-issuer.com",
                "aud": "test-google-client-id-123.apps.googleusercontent.com",
                "exp": str(int(time.time()) + 3600),
                "email": "user@example.com",
                "email_verified": True,
                "name": "Jane Doe",
            }

    monkeypatch.setattr(httpx.Client, "get", lambda self, url, **kwargs: FakeResponse())
    res = client.post("/api/auth/oauth/google", json={"credential": "mock_id_token"})
    assert res.status_code == 400
    assert "invalid google token issuer" in res.json()["detail"].lower()


def test_google_id_token_expired(monkeypatch):
    """Verify that expired Google ID tokens are rejected."""
    class FakeResponse:
        status_code = 200
        def json(self):
            return {
                "iss": "accounts.google.com",
                "aud": "test-google-client-id-123.apps.googleusercontent.com",
                "exp": str(int(time.time()) - 60),  # expired 60 seconds ago
                "email": "user@example.com",
                "email_verified": True,
                "name": "Jane Doe",
            }

    monkeypatch.setattr(httpx.Client, "get", lambda self, url, **kwargs: FakeResponse())
    res = client.post("/api/auth/oauth/google", json={"credential": "mock_id_token"})
    assert res.status_code == 400
    assert "expired" in res.json()["detail"].lower()


def test_google_id_token_unverified_email(monkeypatch):
    """Verify that Google accounts with unverified email addresses are rejected."""
    class FakeResponse:
        status_code = 200
        def json(self):
            return {
                "iss": "accounts.google.com",
                "aud": "test-google-client-id-123.apps.googleusercontent.com",
                "exp": str(int(time.time()) + 3600),
                "email": "unverified@example.com",
                "email_verified": False,
                "name": "Unverified User",
            }

    monkeypatch.setattr(httpx.Client, "get", lambda self, url, **kwargs: FakeResponse())
    res = client.post("/api/auth/oauth/google", json={"credential": "mock_id_token"})
    assert res.status_code == 400
    assert "not verified" in res.json()["detail"].lower()


def test_google_id_token_successful_auth(monkeypatch):
    """Verify that valid Google ID token creates user and session token."""
    class FakeResponse:
        status_code = 200
        def json(self):
            return {
                "iss": "https://accounts.google.com",
                "aud": "test-google-client-id-123.apps.googleusercontent.com",
                "exp": str(int(time.time()) + 3600),
                "email": "verified_user@gmail.com",
                "email_verified": True,
                "name": "Verified Google User",
                "picture": "https://lh3.googleusercontent.com/photo.jpg",
            }

    monkeypatch.setattr(httpx.Client, "get", lambda self, url, **kwargs: FakeResponse())
    res = client.post("/api/auth/oauth/google", json={"credential": "valid_signed_id_token"})
    assert res.status_code == 200
    data = res.json()
    assert "token" in data
    assert data["user"]["email"] == "verified_user@gmail.com"
    assert data["user"]["name"] == "Verified Google User"
    assert data["user"]["avatar_url"] == "https://lh3.googleusercontent.com/photo.jpg"

    # Verify that the session token works with protected endpoints
    me_res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {data['token']}"})
    assert me_res.status_code == 200
    assert me_res.json()["user"]["email"] == "verified_user@gmail.com"


def test_google_code_exchange_missing_secret(monkeypatch):
    """Verify that authorization code exchange fails if server secret is missing."""
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "")
    res = client.post("/api/auth/oauth/google", json={"code": "auth_code_xyz"})
    assert res.status_code == 400
    assert "not configured" in res.json()["detail"].lower()


def test_google_code_exchange_error_from_provider(monkeypatch):
    """Verify error propagation when Google rejects the authorization code."""
    class FakePostResponse:
        status_code = 400
        def json(self):
            return {"error": "invalid_grant", "error_description": "Malformed auth code."}

    monkeypatch.setattr(httpx.Client, "post", lambda self, url, **kwargs: FakePostResponse())
    res = client.post("/api/auth/oauth/google", json={"code": "bad_code_123"})
    assert res.status_code == 400
    assert "Malformed auth code" in res.json()["detail"]


def test_google_code_exchange_successful_flow(monkeypatch):
    """Verify end-to-end authorization code exchange with Google token and userinfo endpoints."""
    class FakeTokenResponse:
        status_code = 200
        def json(self):
            return {
                "access_token": "mock_google_access_token_abc",
                "token_type": "Bearer",
                "expires_in": 3600,
            }

    class FakeUserinfoResponse:
        status_code = 200
        def json(self):
            return {
                "sub": "google_sub_987654",
                "email": "code_exchange_user@gmail.com",
                "email_verified": True,
                "name": "Code Flow User",
                "picture": "https://lh3.googleusercontent.com/code_flow.jpg",
            }

    monkeypatch.setattr(httpx.Client, "post", lambda self, url, **kwargs: FakeTokenResponse())
    monkeypatch.setattr(httpx.Client, "get", lambda self, url, **kwargs: FakeUserinfoResponse())

    res = client.post(
        "/api/auth/oauth/google",
        json={"code": "valid_fresh_auth_code", "redirect_uri": "http://localhost:5173/login"},
    )
    assert res.status_code == 200
    data = res.json()
    assert "token" in data
    assert data["user"]["email"] == "code_exchange_user@gmail.com"
    assert data["user"]["name"] == "Code Flow User"
    assert data["user"]["avatar_url"] == "https://lh3.googleusercontent.com/code_flow.jpg"

    # Verify session authentication
    me_res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {data['token']}"})
    assert me_res.status_code == 200
    assert me_res.json()["user"]["email"] == "code_exchange_user@gmail.com"
