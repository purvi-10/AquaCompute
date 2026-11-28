import os
from contextlib import asynccontextmanager
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import httpx
from pydantic import BaseModel

load_dotenv()

import db
import engine
import llm
from router import route


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database tables on application startup."""
    db.init_db()
    yield


app = FastAPI(title="AquaCompute", lifespan=lifespan)

# Allow CORS for local dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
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


@app.post("/api/auth/register")
def auth_register(req: RegisterRequest) -> dict:
    """Register a new user account and issue a session token."""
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
def auth_login(req: LoginRequest) -> dict:
    """Authenticate an existing user with email and password."""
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
def auth_oauth_setup(req: OAuthSetupRequest) -> dict:
    """Save OAuth credentials to backend environment and persist to .env."""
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
def auth_oauth_google(req: GoogleOAuthRequest) -> dict:
    """Handle Google OAuth via Authorization Code or ID Token or direct profile."""
    email = req.email
    name = req.name or "Google User"
    avatar_url = req.avatar_url or ""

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
        if not client_id:
            raise HTTPException(status_code=400, detail="GOOGLE_CLIENT_ID not configured on server.")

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
def auth_oauth_github(req: GitHubOAuthRequest) -> dict:
    """Handle GitHub OAuth via Authorization Code or direct profile."""
    email = req.email
    name = req.name or "GitHub User"
    avatar_url = req.avatar_url or ""

    if req.code:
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
    """Legacy or direct sign in/register via OAuth provider."""
    if not req.email or not req.provider:
        raise HTTPException(status_code=422, detail="Provider and email are required.")
    user = db.get_or_create_oauth_user(req.name, req.email, req.provider, req.avatar_url)
    token = db.create_session(user["id"])
    return {"token": token, "user": user}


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


@app.post("/chat")
def chat(req: ChatRequest, authorization: str | None = Header(default=None)) -> dict:
    """Process a chat prompt with tier routing, LLM generation, footprint estimation, and persistent conversation logging."""
    if not req.prompt or not req.prompt.strip():
        raise HTTPException(status_code=422, detail="Prompt cannot be empty.")

    token = _extract_bearer(authorization)
    user = db.get_user_by_token(token) if token else None
    user_id = user["id"] if user else None

    # Resolve or create conversation thread
    thread_id = req.conversation_id
    if not thread_id or not db.get_chat_thread(thread_id):
        raw_prompt = req.prompt.strip()
        title = (raw_prompt[:50] + "...") if len(raw_prompt) > 50 else raw_prompt
        thread = db.create_chat_thread(title=title, user_id=user_id, thread_id=thread_id)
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
    """Retrieve chat threads for the current authenticated user or general threads."""
    token = _extract_bearer(authorization)
    user = db.get_user_by_token(token) if token else None
    user_id = user["id"] if user else None
    threads = db.list_chat_threads(user_id=user_id)
    return {"threads": threads}


@app.get("/api/chat/threads/{thread_id}")
def get_thread_details(thread_id: str) -> dict:
    """Retrieve full message history for a specific chat thread."""
    thread = db.get_chat_thread(thread_id)
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")
    messages = db.get_chat_messages(thread_id)
    return {"thread": thread, "messages": messages}


@app.delete("/api/chat/threads/{thread_id}")
def delete_thread(thread_id: str) -> dict:
    """Delete a chat thread and all associated messages."""
    deleted = db.delete_chat_thread(thread_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Thread not found")
    return {"status": "ok", "deleted": True}


@app.get("/history")
def history() -> dict:
    """Return historical runs and cumulative footprint totals."""
    runs = db.list_runs()
    total_reqs = len(runs)
    total_energy = round(sum(r["energy_kwh"] for r in runs), 6)
    total_water = round(sum(r["water_l"] for r in runs), 6)
    total_carbon = round(sum(r["carbon_g"] for r in runs), 4)
    total_baseline = round(sum(r["baseline_water_l"] for r in runs), 6)

    saved_percent = (
        round((1.0 - (total_water / total_baseline)) * 100)
        if total_reqs > 0 and total_baseline > 0
        else 0
    )

    return {
        "runs": runs,
        "totals": {
            "requests": total_reqs,
            "energy_kwh": total_energy,
            "water_l": total_water,
            "carbon_g": total_carbon,
            "baseline_water_l": total_baseline,
            "saved_percent": saved_percent,
        },
    }


# Mount built React frontend dist if present
react_dist = Path(__file__).resolve().parent.parent.parent / "teammate-frontend" / "frontend" / "dist"
if react_dist.is_dir():
    app.mount("/", StaticFiles(directory=str(react_dist), html=True), name="frontend")
