import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import httpx
from pydantic import BaseModel

BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env")
load_dotenv()

import db
import engine
import llm
import rate_limiter
from router import route
from prediction_client import PredictionEngineClient


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database tables on application startup."""
    db.init_db()
    yield


app = FastAPI(title="AquaCompute", lifespan=lifespan)

# Restrict CORS to authorized development and production origins
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000,http://127.0.0.1:8000",
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    prompt: str
    region: str = "IN"
    conversation_id: str | None = None


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


class OAuthRequest(BaseModel):
    provider: str
    email: str
    name: str = ""
    avatar_url: str = ""


class GoogleOAuthRequest(BaseModel):
    code: str | None = None
    credential: str | None = None
    redirect_uri: str | None = None
    email: str | None = None
    name: str | None = None
    avatar_url: str | None = None


class GitHubOAuthRequest(BaseModel):
    code: str | None = None
    redirect_uri: str | None = None
    email: str | None = None
    name: str | None = None
    avatar_url: str | None = None


class OAuthSetupRequest(BaseModel):
    google_client_id: str | None = None
    google_client_secret: str | None = None
    github_client_id: str | None = None
    github_client_secret: str | None = None


def _extract_bearer(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        return ""
    return authorization.split(" ", 1)[1].strip()


def _require_authenticated_user(authorization: str | None = Header(default=None)) -> dict:
    """Ensure caller has an active authenticated session and return user dict."""
    token = _extract_bearer(authorization)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required.")
    user = db.get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Session expired or invalid. Please sign in again.")
    return user


def _require_admin(authorization: str | None = Header(default=None)) -> dict:
    """Ensure the caller has an active authenticated session with role == 'admin'."""
    token = _extract_bearer(authorization)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required.")
    user = db.get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Session expired or invalid.")
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Administrator privileges required.")
    return user


class BudgetUpdateRequest(BaseModel):
    water_budget_l: float
    carbon_budget_kg: float
    token_quota: int



@app.post("/api/auth/register")
def auth_register(req: RegisterRequest, request: Request) -> dict:
    """Register a new user account and issue a session token."""
    rate_limiter.enforce_register_rate_limit(request)
    if not req.email or "@" not in req.email:
        raise HTTPException(status_code=422, detail="Please enter a valid email address.")
    if not req.password or len(req.password) < 6:
        raise HTTPException(status_code=422, detail="Password must be at least 6 characters.")
    try:
        user = db.create_user(req.name, req.email, req.password)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    token = db.create_session(user["id"])
    return {"token": token, "user": user}


@app.post("/api/auth/login")
def auth_login(req: LoginRequest, request: Request) -> dict:
    """Authenticate an existing user with email and password."""
    rate_limiter.enforce_login_rate_limit(request, req.email or "")
    if not req.email or not req.password:
        raise HTTPException(status_code=422, detail="Email and password are required.")
    user = db.authenticate_user(req.email, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = db.create_session(user["id"])
    return {"token": token, "user": user}


@app.get("/api/auth/oauth/config")
def auth_oauth_config() -> dict:
    """Return public OAuth configuration flags and client IDs."""
    g_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    gh_id = os.getenv("GITHUB_CLIENT_ID", "").strip()
    return {
        "google": {
            "enabled": bool(g_id),
            "client_id": g_id,
        },
        "github": {
            "enabled": bool(gh_id),
            "client_id": gh_id,
        },
    }


@app.post("/api/auth/oauth/setup")
def auth_oauth_setup(
    req: OAuthSetupRequest, request: Request, authorization: str | None = Header(default=None)
) -> dict:
    """Save OAuth credentials to backend environment and persist to .env (admin only)."""
    rate_limiter.enforce_oauth_setup_rate_limit(request)
    _require_admin(authorization)

    # Validate against newline / CR injection
    for val in (req.google_client_id, req.google_client_secret, req.github_client_id, req.github_client_secret):
        if val and ("\n" in val or "\r" in val):
            raise HTTPException(status_code=400, detail="Invalid character in OAuth credentials.")

    env_path = Path(__file__).resolve().parent / ".env"
    lines = []
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()

    new_keys = {}
    if req.google_client_id is not None:
        new_keys["GOOGLE_CLIENT_ID"] = req.google_client_id.strip()
    if req.google_client_secret is not None:
        new_keys["GOOGLE_CLIENT_SECRET"] = req.google_client_secret.strip()
    if req.github_client_id is not None:
        new_keys["GITHUB_CLIENT_ID"] = req.github_client_id.strip()
    if req.github_client_secret is not None:
        new_keys["GITHUB_CLIENT_SECRET"] = req.github_client_secret.strip()

    for k, v in new_keys.items():
        os.environ[k] = v

    written_keys = set()
    new_lines = []
    for line in lines:
        trimmed = line.strip()
        if "=" in trimmed and not trimmed.startswith("#"):
            k = trimmed.split("=", 1)[0].strip()
            if k in new_keys:
                new_lines.append(f"{k}={new_keys[k]}")
                written_keys.add(k)
                continue
        new_lines.append(line)
    for k, v in new_keys.items():
        if k not in written_keys:
            new_lines.append(f"{k}={v}")

    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    return {"status": "ok", "config": auth_oauth_config()}


@app.post("/api/auth/oauth/google")
def auth_oauth_google(req: GoogleOAuthRequest, request: Request) -> dict:
    """Handle Google OAuth via Authorization Code or ID Token with mandatory provider verification."""
    rate_limiter.enforce_oauth_rate_limit(request, "google")
    if not req.credential and not req.code:
        allow_mock = os.getenv("ALLOW_MOCK_AUTH", "false").lower() in ("true", "1")
        if allow_mock and req.email:
            email = req.email
            name = req.name or "Mock Google User"
            avatar_url = req.avatar_url or ""
            user = db.get_or_create_oauth_user(name, email, "google", avatar_url)
            token = db.create_session(user["id"])
            return {"token": token, "user": user}
        raise HTTPException(
            status_code=400,
            detail="Missing Google credential or authorization code. Unverified authentication is rejected.",
        )

    email = None
    name = "Google User"
    avatar_url = ""

    # 1. Google ID token (GIS / One Tap)
    if req.credential:
        try:
            with httpx.Client(timeout=10.0) as client:
                res = client.get(
                    "https://oauth2.googleapis.com/tokeninfo",
                    params={"id_token": req.credential},
                )
                if res.status_code != 200:
                    raise HTTPException(status_code=400, detail="Invalid Google credential token.")
                info = res.json()

                # Claims verification
                # 1. Issuer check (must be accounts.google.com)
                iss = info.get("iss")
                if iss not in ("accounts.google.com", "https://accounts.google.com"):
                    raise HTTPException(status_code=400, detail="Invalid Google token issuer.")

                # 2. Audience check (must match configured GOOGLE_CLIENT_ID if configured)
                configured_client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
                aud = info.get("aud")
                if configured_client_id and aud != configured_client_id:
                    raise HTTPException(status_code=400, detail="Google token audience mismatch.")

                # 3. Expiration check
                try:
                    exp = int(info.get("exp", 0))
                    if exp <= time.time():
                        raise HTTPException(status_code=400, detail="Google token has expired.")
                except (ValueError, TypeError):
                    raise HTTPException(status_code=400, detail="Google token expiry invalid.")

                # 4. Verified email check
                email_verified = info.get("email_verified")
                if email_verified not in (True, "true", "True", 1):
                    raise HTTPException(status_code=400, detail="Google account email is not verified.")

                email = info.get("email")
                name = info.get("name") or name
                avatar_url = info.get("picture") or avatar_url
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Google token verification failed: {exc}") from exc

    # 2. Authorization code flow
    elif req.code:
        client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
        client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
        if not client_id or not client_secret:
            raise HTTPException(
                status_code=400,
                detail="Google OAuth is not configured on server (missing GOOGLE_CLIENT_ID or GOOGLE_CLIENT_SECRET).",
            )

        redirect_uri = req.redirect_uri or "http://localhost:5173/login"
        try:
            with httpx.Client(timeout=15.0) as client:
                token_res = client.post(
                    "https://oauth2.googleapis.com/token",
                    data={
                        "code": req.code,
                        "client_id": client_id,
                        "client_secret": client_secret,
                        "redirect_uri": redirect_uri,
                        "grant_type": "authorization_code",
                    },
                )
                token_data = token_res.json()
                if token_res.status_code != 200:
                    error_msg = token_data.get("error_description") or token_data.get("error") or "Google code exchange failed."
                    raise HTTPException(status_code=400, detail=error_msg)

                access_token = token_data.get("access_token")
                userinfo_res = client.get(
                    "https://www.googleapis.com/oauth2/v3/userinfo",
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                if userinfo_res.status_code != 200:
                    raise HTTPException(status_code=400, detail="Failed to fetch Google user profile.")
                userinfo = userinfo_res.json()
                email = userinfo.get("email")
                email_verified = userinfo.get("email_verified")
                if email_verified not in (True, "true", "True", 1):
                    raise HTTPException(status_code=400, detail="Google account email is not verified.")
                name = userinfo.get("name") or name
                avatar_url = userinfo.get("picture") or avatar_url
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Google authentication failed: {exc}") from exc

    if not email:
        raise HTTPException(status_code=422, detail="Unable to retrieve verified email from Google.")

    user = db.get_or_create_oauth_user(name, email, "google", avatar_url)
    token = db.create_session(user["id"])
    return {"token": token, "user": user}


@app.post("/api/auth/oauth/github")
def auth_oauth_github(req: GitHubOAuthRequest, request: Request) -> dict:
    """Handle GitHub OAuth via Authorization Code with server-side provider verification."""
    rate_limiter.enforce_oauth_rate_limit(request, "github")
    if not req.code:
        allow_mock = os.getenv("ALLOW_MOCK_AUTH", "false").lower() in ("true", "1")
        if allow_mock and req.email:
            email = req.email
            name = req.name or "Mock GitHub User"
            avatar_url = req.avatar_url or ""
            user = db.get_or_create_oauth_user(name, email, "github", avatar_url)
            token = db.create_session(user["id"])
            return {"token": token, "user": user}
        raise HTTPException(
            status_code=400,
            detail="Missing GitHub authorization code. Unverified authentication is rejected.",
        )

    email = None
    name = "GitHub User"
    avatar_url = ""

    client_id = os.getenv("GITHUB_CLIENT_ID", "").strip()
    client_secret = os.getenv("GITHUB_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        raise HTTPException(status_code=400, detail="GITHUB_CLIENT_ID or GITHUB_CLIENT_SECRET not configured on server.")

    redirect_uri = req.redirect_uri or "http://localhost:5173/login"
    try:
        with httpx.Client(timeout=15.0) as client:
            token_res = client.post(
                "https://github.com/login/oauth/access_token",
                json={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "code": req.code,
                    "redirect_uri": redirect_uri,
                },
                headers={"Accept": "application/json"},
            )
            token_data = token_res.json()
            if "error" in token_data:
                error_msg = token_data.get("error_description") or token_data.get("error")
                raise HTTPException(status_code=400, detail=error_msg)

            access_token = token_data.get("access_token")
            if not access_token:
                raise HTTPException(status_code=400, detail="No access token returned from GitHub.")

            user_res = client.get(
                "https://api.github.com/user",
                headers={"Authorization": f"Bearer {access_token}", "User-Agent": "AquaCompute"},
            )
            if user_res.status_code != 200:
                raise HTTPException(status_code=400, detail="Failed to fetch GitHub profile.")
            gh_user = user_res.json()
            name = gh_user.get("name") or gh_user.get("login") or name
            avatar_url = gh_user.get("avatar_url") or avatar_url
            email = gh_user.get("email")

            if not email:
                emails_res = client.get(
                    "https://api.github.com/user/emails",
                    headers={"Authorization": f"Bearer {access_token}", "User-Agent": "AquaCompute"},
                )
                if emails_res.status_code == 200:
                    emails_list = emails_res.json()
                    for item in emails_list:
                        if item.get("primary") and item.get("verified"):
                            email = item.get("email")
                            break
                    if not email and emails_list:
                        email = emails_list[0].get("email")

            if not email:
                email = f"{gh_user.get('login')}@users.noreply.github.com"
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"GitHub authentication failed: {exc}") from exc

    if not email:
        raise HTTPException(status_code=422, detail="Unable to retrieve verified email from GitHub.")

    user = db.get_or_create_oauth_user(name, email, "github", avatar_url)
    token = db.create_session(user["id"])
    return {"token": token, "user": user}


@app.post("/api/auth/oauth")
def auth_oauth(req: OAuthRequest) -> dict:
    """Legacy unverified OAuth endpoint - disabled for security."""
    raise HTTPException(
        status_code=410,
        detail="Legacy unverified OAuth endpoint has been deprecated and disabled. Use verified OAuth endpoints.",
    )


@app.get("/api/auth/me")
def auth_me(authorization: str | None = Header(default=None)) -> dict:
    """Return the currently authenticated user from the bearer token."""
    token = _extract_bearer(authorization)
    user = db.get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Session expired or invalid.")
    return {"user": user}


@app.post("/api/auth/logout")
def auth_logout(authorization: str | None = Header(default=None)) -> dict:
    """Revoke the current session token."""
    token = _extract_bearer(authorization)
    db.delete_session(token)
    return {"status": "ok"}


@app.get("/health")
def health() -> dict:
    """Return application health status."""
    return {"status": "ok"}


@app.get("/chat")
def get_chat_page():
    index_file = react_dist / "index.html"
    if index_file.is_file():
        return FileResponse(index_file)
    raise HTTPException(status_code=404, detail="Frontend index.html not found.")


@app.post("/chat")
def chat(
    req: ChatRequest, request: Request, authorization: str | None = Header(default=None)
) -> dict:
    """Process a chat prompt with tier routing, LLM generation, footprint estimation, and persistent conversation logging."""
    token = _extract_bearer(authorization)
    user = db.get_user_by_token(token) if token else None
    user_id = user["id"] if user else None

    # Rate limiting: keyed by user_id for authenticated sessions (anti-multi-session bypass) or IP for guests
    rate_limiter.enforce_chat_rate_limit(request, user_id)

    if not req.prompt or not req.prompt.strip():
        raise HTTPException(status_code=422, detail="Prompt cannot be empty.")

    # Resolve or create conversation thread with strict ownership checks
    thread_id = req.conversation_id
    if thread_id:
        existing_thread = db.get_chat_thread(thread_id)
        if existing_thread:
            if existing_thread.get("user_id") is not None:
                if not user or existing_thread["user_id"] != user["id"]:
                    raise HTTPException(status_code=403, detail="Forbidden: You do not own this conversation.")
        else:
            raw_prompt = req.prompt.strip()
            title = (raw_prompt[:50] + "...") if len(raw_prompt) > 50 else raw_prompt
            thread = db.create_chat_thread(title=title, user_id=user_id, thread_id=thread_id)
            thread_id = thread["id"]
    else:
        raw_prompt = req.prompt.strip()
        title = (raw_prompt[:50] + "...") if len(raw_prompt) > 50 else raw_prompt
        thread = db.create_chat_thread(title=title, user_id=user_id)
        thread_id = thread["id"]

    # Save user message to thread
    db.save_chat_message(thread_id, "user", req.prompt)

    routing = route(req.prompt)
    tier = routing["tier"]
    model_info = llm.TIER_MODELS[tier]
    max_tokens = llm.TIER_MAX_TOKENS.get(tier, 320)

    try:
        answer = llm.ask(req.prompt, model_info["id"], max_tokens=max_tokens)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"LLM call failed: {exc}") from exc

    in_tokens = answer["input_tokens"]
    out_tokens = answer["output_tokens"]

    fp = engine.estimate(tier, in_tokens, out_tokens, req.region)
    baseline = engine.estimate("large", in_tokens, out_tokens, req.region)

    # Save assistant reply to thread
    db.save_chat_message(
        thread_id,
        "assistant",
        answer["text"],
        routing={
            "tier": tier,
            "model_name": model_info["name"],
            "model_id": model_info["id"],
            "reason": routing["reason"],
            "estimated_tokens": routing["tokens"],
        },
        footprint=fp,
    )

    # Save execution run record
    db.save_run(
        {
            "prompt": req.prompt,
            "tier": tier,
            "model_name": model_info["name"],
            "input_tokens": in_tokens,
            "output_tokens": out_tokens,
            "reason": routing["reason"],
            "energy_kwh": fp["energy_kwh"],
            "direct_water_l": fp["direct_water_l"],
            "indirect_water_l": fp["indirect_water_l"],
            "water_l": fp["water_l"],
            "carbon_g": fp["carbon_g"],
            "baseline_water_l": baseline["water_l"],
            "user_id": user_id,
            "reply": answer["text"],
        }
    )

    # Persist authentic user compute usage record if authenticated
    if user_id is not None:
        try:
            db.record_compute_usage(
                {
                    "user_id": user_id,
                    "computation_type": "chat",
                    "provider": "groq",
                    "model": model_info["name"],
                    "input_tokens": in_tokens,
                    "output_tokens": out_tokens,
                    "total_tokens": in_tokens + out_tokens,
                    "compute_duration": 0.0,
                    "water_litres": fp["water_l"],
                    "carbon_kg_co2e": round(fp["carbon_g"] / 1000.0, 6),
                    "calculation_method": "engine.estimate.v1",
                    "status": "completed",
                    "metadata": {
                        "tier": tier,
                        "model_id": model_info["id"],
                        "energy_kwh": fp["energy_kwh"],
                        "region": req.region,
                    },
                }
            )
        except Exception:
            pass


    return {
        "reply": answer["text"],
        "conversation_id": thread_id,
        "routing": {
            "tier": tier,
            "model_name": model_info["name"],
            "model_id": model_info["id"],
            "reason": routing["reason"],
            "estimated_tokens": routing["tokens"],
        },
        "usage": {
            "input_tokens": in_tokens,
            "output_tokens": out_tokens,
        },
        "footprint": fp,
    }


@app.get("/api/chat/threads")
def get_chat_threads(authorization: str | None = Header(default=None)) -> dict:
    """Retrieve chat threads for the current authenticated user."""
    token = _extract_bearer(authorization)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required to view conversations.")
    user = db.get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Session expired or invalid.")
    threads = db.list_chat_threads(user_id=user["id"])
    return {"threads": threads}


@app.get("/api/chat/threads/{thread_id}")
def get_thread_details(thread_id: str, authorization: str | None = Header(default=None)) -> dict:
    """Retrieve full message history for a specific chat thread owned by the authenticated user."""
    token = _extract_bearer(authorization)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required to view conversation.")
    user = db.get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Session expired or invalid.")
    thread = db.get_chat_thread(thread_id)
    if not thread or thread.get("user_id") != user["id"]:
        raise HTTPException(status_code=404, detail="Thread not found")
    messages = db.get_chat_messages(thread_id)
    return {"thread": thread, "messages": messages}


@app.delete("/api/chat/threads/{thread_id}")
def delete_thread(thread_id: str, authorization: str | None = Header(default=None)) -> dict:
    """Delete a chat thread owned by the authenticated user and all associated messages."""
    token = _extract_bearer(authorization)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required to delete conversation.")
    user = db.get_user_by_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Session expired or invalid.")
    thread = db.get_chat_thread(thread_id)
    if not thread or thread.get("user_id") != user["id"]:
        raise HTTPException(status_code=404, detail="Thread not found")
    deleted = db.delete_chat_thread(thread_id, user_id=user["id"])
    if not deleted:
        raise HTTPException(status_code=404, detail="Thread not found")
    return {"status": "ok", "deleted": True}


@app.get("/api/predict/options")
@app.get("/api/v1/model/options")
def get_predict_options() -> dict:
    """Return authentic supported hardware, workloads, and regional factors."""
    return {
        "hardware": list(engine.EMPIRICAL_NODE_POWER_W.keys()),
        "models": list(engine.MODEL_MULTIPLIERS.keys()),
        "locations": engine.REGIONAL_FACTORS,
        "workload_types": ["LLM Inference", "Image Generation", "Model Training", "Fine-Tuning", "Data Processing"],
    }


class PredictWorkloadRequest(BaseModel):
    workloadType: str = "LLM Inference"
    modelCategory: str = "GPT-4 class"
    gpuModel: str = "NVIDIA H100"
    gpuCount: int = 1
    batchSize: int = 32
    tokens: int = 1000
    location: str = "US-West (Oregon)"
    pue: float = 1.18
    wue: float = 0.8
    prediction_id: str | None = None
    idempotency_key: str | None = None


@app.post("/api/predict")
@app.post("/api/v1/predict/workload")
def predict_workload_endpoint(
    req: PredictWorkloadRequest, request: Request, authorization: str | None = Header(default=None)
) -> dict:
    """Calculate authentic GPU energy, water accounting, carbon, and AWARE scarcity, and save to telemetry."""
    token = _extract_bearer(authorization)
    user = db.get_user_by_token(token) if token else None
    user_id = user["id"] if user else None

    # Rate limiting: keyed by user_id for authenticated sessions or IP for guests
    rate_limiter.enforce_predict_rate_limit(request, user_id)

    remote_engine_url = os.getenv("PREDICTION_ENGINE_URL", "").strip()
    result = None
    if remote_engine_url:
        try:
            pred_client = PredictionEngineClient(base_url=remote_engine_url)
            result = pred_client.combined_analysis(req.model_dump())
        except Exception:
            result = None

    if not result:
        result = engine.predict_workload(req.model_dump())

    # Log to persistent database
    db.save_run(
        {
            "prompt": f"Simulation: {req.workloadType} ({req.modelCategory}) on {req.gpuCount}x {req.gpuModel} in {req.location}",
            "tier": "prediction_engine",
            "model_name": f"{req.gpuModel} ({req.modelCategory})",
            "input_tokens": req.tokens if "Inference" in req.workloadType else req.batchSize,
            "output_tokens": int(result["durationSeconds"]),
            "reason": f"Predicted Node Power: {result['meanGpuPowerW']} W | Risk: {result['waterRisk']} | PUE {req.pue}",
            "energy_kwh": result["itEnergy"],
            "direct_water_l": result["directWater"],
            "indirect_water_l": result["indirectWater"],
            "water_l": result["totalWater"],
            "carbon_g": result["carbon_g"],
            "baseline_water_l": round(result["totalWater"] * 1.35, 6),
            "user_id": user_id,
            "reply": f"Predicted IT Energy: {result['itEnergy']} kWh, Water: {result['totalWater']} L, Carbon: {result['carbonEmissions']} kg CO2.",
        }
    )

    # Persist authentic user compute usage record if authenticated (tokens strictly 0 for non-LLM simulations)
    if user_id is not None:
        try:
            db.record_compute_usage(
                {
                    "user_id": user_id,
                    "computation_type": "prediction",
                    "provider": "aquacompute_engine",
                    "model": f"{req.gpuModel} ({req.modelCategory})",
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0,
                    "compute_duration": float(result.get("durationSeconds", 0.0)),
                    "water_litres": float(result.get("totalWater", 0.0)),
                    "carbon_kg_co2e": float(result.get("carbonEmissions", 0.0)),
                    "calculation_method": "engine.predict_workload.v1",
                    "status": "completed",
                    "metadata": {
                        "workloadType": req.workloadType,
                        "gpuModel": req.gpuModel,
                        "gpuCount": req.gpuCount,
                        "batchSize": req.batchSize,
                        "location": req.location,
                        "itEnergy": result.get("itEnergy"),
                        "meanGpuPowerW": result.get("meanGpuPowerW"),
                        "waterRisk": result.get("waterRisk"),
                    },
                }
            )
        except Exception:
            pass

        # Persist full prediction configuration and results to dedicated prediction history table
        try:
            pred_record = db.save_prediction_history(
                user_id=user_id,
                config=req.model_dump(exclude={"prediction_id", "idempotency_key"}),
                result=result,
                idempotency_key=req.idempotency_key,
                prediction_id=req.prediction_id,
            )
            result["prediction_id"] = pred_record["id"]
        except Exception:
            pass

    return result


@app.get("/api/predictions/history")
def get_prediction_history_list(
    limit: int = 50,
    offset: int = 0,
    authorization: str | None = Header(default=None),
) -> dict:
    """Return paginated prediction history for the authenticated user, newest first."""
    user = _require_authenticated_user(authorization)
    return db.list_prediction_history(user_id=user["id"], limit=limit, offset=offset)


@app.get("/api/predictions/history/{prediction_id}")
def get_prediction_history_detail(
    prediction_id: str,
    authorization: str | None = Header(default=None),
) -> dict:
    """Return complete saved prediction details with verified user ownership."""
    user = _require_authenticated_user(authorization)
    record = db.get_prediction_history(prediction_id, user_id=user["id"])
    if not record:
        raise HTTPException(status_code=404, detail="Prediction record not found.")
    return {"prediction": record}


@app.delete("/api/predictions/history/{prediction_id}")
def delete_prediction_history_record(
    prediction_id: str,
    authorization: str | None = Header(default=None),
) -> dict:
    """Delete a specific prediction history record owned by the authenticated user."""
    user = _require_authenticated_user(authorization)
    deleted = db.delete_prediction_history(prediction_id, user_id=user["id"])
    if not deleted:
        raise HTTPException(status_code=404, detail="Prediction record not found.")
    return {"status": "ok", "deleted": True, "id": prediction_id}



@app.get("/history")
@app.get("/api/history")
def history(authorization: str | None = Header(default=None)) -> dict:
    """Return historical runs and cumulative footprint totals, protecting private user prompts."""
    token = _extract_bearer(authorization)
    user = db.get_user_by_token(token) if token else None
    user_id = user["id"] if user else None

    # Authenticated user sees their own runs + benchmarks; unauthenticated sees only public benchmarks
    runs = db.list_runs(user_id=user_id)
    totals = db.get_aggregate_totals()

    return {
        "runs": runs,
        "totals": totals,
    }


# =====================================================================
# DYNAMIC PROFILE ANALYTICS & FOOTPRINT ENDPOINTS
# =====================================================================

@app.get("/api/analytics/footprint")
def get_analytics_footprint(
    request: Request, authorization: str | None = Header(default=None)
) -> dict:
    """Return authentic environmental footprint metrics and monthly budgets for the authenticated user."""
    user = _require_authenticated_user(authorization)
    rate_limiter.enforce_analytics_rate_limit(request, user["id"])
    return db.get_user_footprint_analytics(user["id"])


@app.get("/api/analytics/usage/trends")
def get_analytics_usage_trends(
    request: Request,
    days: int = 7,
    authorization: str | None = Header(default=None),
) -> dict:
    """Return daily water and carbon consumption trends for the authenticated user."""
    user = _require_authenticated_user(authorization)
    rate_limiter.enforce_analytics_rate_limit(request, user["id"])
    safe_days = max(1, min(90, days))
    trends = db.get_user_usage_trends(user["id"], days=safe_days)
    return {"trends": trends, "days": safe_days}


@app.get("/api/analytics/tokens")
def get_analytics_tokens(
    request: Request,
    months: int = 6,
    authorization: str | None = Header(default=None),
) -> dict:
    """Return actual token usage and monthly quota breakdown for the authenticated user."""
    user = _require_authenticated_user(authorization)
    rate_limiter.enforce_analytics_rate_limit(request, user["id"])
    safe_months = max(1, min(24, months))
    return db.get_user_token_analytics(user["id"], months=safe_months)


@app.get("/api/analytics/summary")
def get_analytics_summary(
    request: Request, authorization: str | None = Header(default=None)
) -> dict:
    """Return complete consolidated footprint, token, and usage analytics for profile dashboard."""
    user = _require_authenticated_user(authorization)
    rate_limiter.enforce_analytics_rate_limit(request, user["id"])
    return db.get_user_analytics_summary(user["id"])


@app.get("/api/analytics/budgets")
def get_analytics_budgets(
    request: Request, authorization: str | None = Header(default=None)
) -> dict:
    """Return current monthly budgets for the authenticated user."""
    user = _require_authenticated_user(authorization)
    rate_limiter.enforce_analytics_rate_limit(request, user["id"])
    return db.get_user_budgets(user["id"])


@app.put("/api/analytics/budgets")
@app.post("/api/analytics/budgets")
def update_analytics_budgets(
    req: BudgetUpdateRequest,
    request: Request,
    authorization: str | None = Header(default=None),
) -> dict:
    """Update custom monthly water, carbon, and token budgets for the authenticated user."""
    user = _require_authenticated_user(authorization)
    rate_limiter.enforce_analytics_rate_limit(request, user["id"])
    if req.water_budget_l <= 0 or req.carbon_budget_kg <= 0 or req.token_quota <= 0:
        raise HTTPException(status_code=422, detail="Budgets must be strictly positive numbers.")
    return db.set_user_budgets(
        user["id"], req.water_budget_l, req.carbon_budget_kg, req.token_quota
    )


# Mount built React frontend dist and serve SPA fallback for client-side routing
react_dist = Path(__file__).resolve().parent.parent.parent / "teammate-frontend" / "frontend" / "dist"
if react_dist.is_dir():
    assets_dir = react_dist / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        target = react_dist / full_path
        if full_path and target.is_file():
            return FileResponse(target)
        index_file = react_dist / "index.html"
        if index_file.is_file():
            return FileResponse(index_file)
        raise HTTPException(status_code=404, detail="Not Found")
