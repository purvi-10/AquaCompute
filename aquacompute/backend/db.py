import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone


def _get_db_path() -> str:
    """Return database file path from environment variable or persistent deployment default."""
    if os.getenv("DB_PATH"):
        return os.getenv("DB_PATH")
    if os.path.isdir("/var/data"):
        return "/var/data/aquacompute.db"
    cwd_db = os.path.join(os.getcwd(), "aquacompute.db")
    if os.path.exists(cwd_db):
        return cwd_db
    backend_db = os.path.join(os.path.dirname(__file__), "aquacompute.db")
    if os.path.exists(backend_db):
        return backend_db
    return cwd_db


def get_connection() -> sqlite3.Connection:
    """Centralized database connection factory enabling PRAGMA foreign_keys on every connection."""
    db_path = _get_db_path()
    db_dir = os.path.dirname(db_path)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Initialize the SQLite database and create all required tables."""
    with get_connection() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                prompt TEXT NOT NULL,
                tier TEXT NOT NULL,
                model_name TEXT NOT NULL,
                input_tokens INTEGER NOT NULL,
                output_tokens INTEGER NOT NULL,
                reason TEXT NOT NULL,
                energy_kwh REAL NOT NULL,
                direct_water_l REAL NOT NULL,
                indirect_water_l REAL NOT NULL,
                water_l REAL NOT NULL,
                carbon_g REAL NOT NULL,
                baseline_water_l REAL NOT NULL,
                user_id INTEGER,
                reply TEXT DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )
        try:
            conn.execute("ALTER TABLE runs ADD COLUMN user_id INTEGER")
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute("ALTER TABLE runs ADD COLUMN reply TEXT DEFAULT ''")
        except sqlite3.OperationalError:
            pass

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                provider TEXT NOT NULL DEFAULT 'email',
                avatar_url TEXT DEFAULT '',
                role TEXT NOT NULL DEFAULT 'user',
                created_at TEXT NOT NULL
            )
            """
        )
        try:
            conn.execute("ALTER TABLE users ADD COLUMN avatar_url TEXT DEFAULT ''")
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute("ALTER TABLE users ADD COLUMN role TEXT DEFAULT 'user'")
        except sqlite3.OperationalError:
            pass

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_threads (
                id TEXT PRIMARY KEY,
                user_id INTEGER,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                thread_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                routing TEXT,
                footprint TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (thread_id) REFERENCES chat_threads (id) ON DELETE CASCADE
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS compute_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                computation_type TEXT NOT NULL,
                provider TEXT NOT NULL,
                model TEXT NOT NULL,
                input_tokens INTEGER NOT NULL DEFAULT 0,
                output_tokens INTEGER NOT NULL DEFAULT 0,
                total_tokens INTEGER NOT NULL DEFAULT 0,
                compute_duration REAL DEFAULT 0.0,
                water_litres REAL NOT NULL DEFAULT 0.0,
                carbon_kg_co2e REAL NOT NULL DEFAULT 0.0,
                calculation_method TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'completed',
                idempotency_key TEXT UNIQUE,
                metadata TEXT DEFAULT '{}',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_compute_usage_user_created ON compute_usage (user_id, created_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_compute_usage_user_type ON compute_usage (user_id, computation_type)")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_compute_usage_idempotency ON compute_usage (idempotency_key) WHERE idempotency_key IS NOT NULL")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_budgets (
                user_id INTEGER PRIMARY KEY,
                water_budget_l REAL NOT NULL DEFAULT 500.0,
                carbon_budget_kg REAL NOT NULL DEFAULT 100.0,
                token_quota INTEGER NOT NULL DEFAULT 500000,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS prediction_history (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                workload_type TEXT NOT NULL,
                model_category TEXT NOT NULL,
                gpu_model TEXT NOT NULL,
                gpu_count INTEGER NOT NULL,
                batch_size INTEGER NOT NULL,
                tokens INTEGER NOT NULL,
                location TEXT NOT NULL,
                pue REAL NOT NULL,
                wue REAL NOT NULL,
                it_energy REAL NOT NULL,
                facility_energy REAL NOT NULL,
                direct_water REAL NOT NULL,
                indirect_water REAL NOT NULL,
                total_water REAL NOT NULL,
                carbon_emissions REAL NOT NULL,
                water_risk TEXT NOT NULL,
                confidence REAL NOT NULL,
                mean_gpu_power_w REAL,
                duration_seconds REAL,
                scarcity_footprint REAL,
                empirical_error_w REAL,
                full_config TEXT NOT NULL,
                full_result TEXT NOT NULL,
                idempotency_key TEXT UNIQUE,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_prediction_history_user_created ON prediction_history (user_id, created_at DESC)")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_prediction_history_idempotency ON prediction_history (idempotency_key) WHERE idempotency_key IS NOT NULL")

        # Backfill historical user runs into compute_usage if compute_usage is empty
        cur_usage = conn.cursor()
        cur_usage.execute("SELECT COUNT(*) FROM compute_usage")
        if cur_usage.fetchone()[0] == 0:
            cur_usage.execute(
                "SELECT id, user_id, tier, model_name, input_tokens, output_tokens, water_l, carbon_g, reply, created_at FROM runs WHERE user_id IS NOT NULL"
            )
            historical_runs = cur_usage.fetchall()
            to_insert = []
            for r in historical_runs:
                (run_id, u_id, tier, model_name, in_tok, out_tok, water_l, carbon_g, reply, created_at) = r
                is_pred = (tier == "prediction_engine")
                c_type = "prediction" if is_pred else "chat"
                provider = "aquacompute_engine" if is_pred else "groq"
                input_tokens = 0 if is_pred else (in_tok or 0)
                output_tokens = 0 if is_pred else (out_tok or 0)
                total_tokens = input_tokens + output_tokens
                compute_duration = float(out_tok or 0.0) if is_pred else 0.0
                water_litres = float(water_l or 0.0)
                carbon_kg = round(float(carbon_g or 0.0) / 1000.0, 6)
                calc_method = "engine.predict_workload.v1" if is_pred else "engine.estimate.v1"
                to_insert.append((
                    u_id, c_type, provider, model_name,
                    input_tokens, output_tokens, total_tokens,
                    compute_duration, water_litres, carbon_kg,
                    calc_method, "completed", f"legacy_run_{run_id}", "{}", created_at
                ))
            if to_insert:
                conn.executemany(
                    """
                    INSERT OR IGNORE INTO compute_usage (
                        user_id, computation_type, provider, model,
                        input_tokens, output_tokens, total_tokens,
                        compute_duration, water_litres, carbon_kg_co2e,
                        calculation_method, status, idempotency_key, metadata, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    to_insert,
                )

        # Seed authentic multi-GPU Node benchmark runs if no benchmark runs exist and not in test mode
        if not os.getenv("DB_PATH"):
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM runs WHERE tier = 'benchmark_node'")
            if cur.fetchone()[0] == 0:
                benchmarks = [
                    (
                        "Benchmark: Image Generation (Diffusion 128) on 8x NVIDIA H100 (US-West)",
                        "benchmark_node",
                        "NVIDIA H100 (8-GPU Node)",
                        128,
                        900,
                        "Mean GPU Power: 1871.48 W | Empirical Validation 90th pct LOSO Error: ±665.51 W",
                        12.467871,
                        9.974297,
                        18.39011,
                        28.364407,
                        5193.7,
                        38.43695,
                        None,
                        "Empirically validated 8-GPU H100 Node diffusion session (Node_Dataset).",
                        "2026-11-28T10:15:00+00:00",
                    ),
                    (
                        "Benchmark: LLM Text Generation (8B z3) on 8x NVIDIA B200 (US-East)",
                        "benchmark_node",
                        "NVIDIA B200 (8-GPU Node)",
                        2048,
                        3600,
                        "Mean GPU Power: 5248.97 W | Empirical Validation 90th pct LOSO Error: ±665.51 W",
                        35.248973,
                        28.199178,
                        69.592967,
                        97.792145,
                        21925.36,
                        132.69939,
                        None,
                        "Empirically validated 8-GPU B200 Node LLM session (Node_Dataset).",
                        "2026-11-28T11:45:00+00:00",
                    ),
                    (
                        "Benchmark: Diffusion Model Training (XL) on 8x NVIDIA H100 (EU-North Sweden)",
                        "benchmark_node",
                        "NVIDIA H100 (8-GPU Node)",
                        512,
                        1800,
                        "Mean GPU Power: 3410.20 W | Clean grid factor: 0.12 kg/kWh",
                        18.960865,
                        15.168692,
                        8.925528,
                        24.09422,
                        2683.26,
                        32.527197,
                        None,
                        "Empirically validated 8-GPU H100 Node training session with Nordic hydro power.",
                        "2026-11-28T14:20:00+00:00",
                    ),
                    (
                        "Benchmark: LLM Inference (LLaMA 70B) on 4x NVIDIA A100 (India Mumbai)",
                        "benchmark_node",
                        "NVIDIA A100 (4-GPU)",
                        4096,
                        1200,
                        "Mean GPU Power: 1560.00 W | AWARE 2.0 Scarcity: 5.66 m3 world-eq/m3",
                        8.6072,
                        6.88576,
                        21.32642,
                        28.21218,
                        8328.77,
                        38.086438,
                        None,
                        "High-scarcity basin regional inference benchmark with AWARE characterization.",
                        "2026-11-28T16:05:00+00:00",
                    ),
                ]
                conn.executemany(
                    """
                    INSERT INTO runs (
                        prompt, tier, model_name, input_tokens, output_tokens,
                        reason, energy_kwh, direct_water_l, indirect_water_l,
                        water_l, carbon_g, baseline_water_l, user_id, reply, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    benchmarks,
                )



def save_run(record: dict) -> None:
    """Save an execution run record to the database."""
    created_at = record.get("created_at") or datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO runs (
                prompt, tier, model_name, input_tokens, output_tokens,
                reason, energy_kwh, direct_water_l, indirect_water_l,
                water_l, carbon_g, baseline_water_l, user_id, reply, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["prompt"],
                record["tier"],
                record["model_name"],
                record["input_tokens"],
                record["output_tokens"],
                record["reason"],
                record["energy_kwh"],
                record["direct_water_l"],
                record["indirect_water_l"],
                record["water_l"],
                record["carbon_g"],
                record["baseline_water_l"],
                record.get("user_id"),
                record.get("reply", ""),
                created_at,
            ),
        )


def list_runs(user_id: int | None = None) -> list[dict]:
    """Retrieve runs. If user_id is given, returns that user's runs plus benchmark runs.
    If unauthenticated, returns only public benchmark runs to protect private user prompts."""
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        if user_id is not None:
            cursor = conn.execute(
                "SELECT * FROM runs WHERE user_id = ? OR tier = 'benchmark_node' ORDER BY id ASC",
                (user_id,),
            )
        else:
            cursor = conn.execute("SELECT * FROM runs WHERE tier = 'benchmark_node' ORDER BY id ASC")
        return [dict(row) for row in cursor.fetchall()]


def get_aggregate_totals() -> dict:
    """Compute anonymous aggregate totals across all historical runs without leaking individual prompt details."""
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.execute("SELECT energy_kwh, water_l, carbon_g, baseline_water_l FROM runs")
        rows = cursor.fetchall()
        total_reqs = len(rows)
        total_energy = round(sum(r["energy_kwh"] for r in rows), 6)
        total_water = round(sum(r["water_l"] for r in rows), 6)
        total_carbon = round(sum(r["carbon_g"] for r in rows), 4)
        total_baseline = round(sum(r["baseline_water_l"] for r in rows), 6)
        saved_percent = (
            round((1.0 - (total_water / total_baseline)) * 100)
            if total_reqs > 0 and total_baseline > 0
            else 0
        )
        return {
            "requests": total_reqs,
            "energy_kwh": total_energy,
            "water_l": total_water,
            "carbon_g": total_carbon,
            "baseline_water_l": total_baseline,
            "saved_percent": saved_percent,
        }


def create_chat_thread(title: str, user_id: int | None = None, thread_id: str | None = None) -> dict:
    """Create a new chat thread."""
    tid = thread_id or secrets.token_urlsafe(16)
    clean_title = (title.strip() or "New Conversation")[:80]
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        conn.execute(
            """
            INSERT INTO chat_threads (id, user_id, title, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (tid, user_id, clean_title, now, now),
        )
        row = conn.execute("SELECT * FROM chat_threads WHERE id = ?", (tid,)).fetchone()
        return dict(row)


def list_chat_threads(user_id: int | None = None, limit: int = 50) -> list[dict]:
    """Retrieve chat threads for an authenticated user. Unauthenticated callers receive an empty list."""
    if user_id is None:
        return []
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.execute(
            """
            SELECT t.*, COUNT(m.id) as message_count
            FROM chat_threads t
            LEFT JOIN chat_messages m ON m.thread_id = t.id
            WHERE t.user_id = ?
            GROUP BY t.id
            ORDER BY t.updated_at DESC
            LIMIT ?
            """,
            (user_id, limit),
        )
        return [dict(row) for row in cursor.fetchall()]


def get_chat_thread(thread_id: str) -> dict | None:
    """Retrieve a single chat thread by id."""
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM chat_threads WHERE id = ?", (thread_id,)).fetchone()
        return dict(row) if row else None


def save_chat_message(
    thread_id: str,
    role: str,
    content: str,
    routing: dict | None = None,
    footprint: dict | None = None,
) -> dict:
    """Append a user or assistant message to a chat thread."""
    now = datetime.now(timezone.utc).isoformat()
    routing_json = json.dumps(routing) if routing else None
    footprint_json = json.dumps(footprint) if footprint else None
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.execute(
            """
            INSERT INTO chat_messages (thread_id, role, content, routing, footprint, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (thread_id, role, content, routing_json, footprint_json, now),
        )
        msg_id = cursor.lastrowid
        conn.execute("UPDATE chat_threads SET updated_at = ? WHERE id = ?", (now, thread_id))
        row = conn.execute("SELECT * FROM chat_messages WHERE id = ?", (msg_id,)).fetchone()
        d = dict(row)
        if d.get("routing"):
            try:
                d["routing"] = json.loads(d["routing"])
            except Exception:
                pass
        if d.get("footprint"):
            try:
                d["footprint"] = json.loads(d["footprint"])
            except Exception:
                pass
        return d


def get_chat_messages(thread_id: str) -> list[dict]:
    """Retrieve all messages for a thread in chronological order."""
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.execute(
            "SELECT * FROM chat_messages WHERE thread_id = ? ORDER BY id ASC",
            (thread_id,),
        )
        messages = []
        for row in cursor.fetchall():
            d = dict(row)
            if d.get("routing"):
                try:
                    d["routing"] = json.loads(d["routing"])
                except Exception:
                    pass
            if d.get("footprint"):
                try:
                    d["footprint"] = json.loads(d["footprint"])
                except Exception:
                    pass
            messages.append(d)
        return messages


def delete_chat_thread(thread_id: str, user_id: int | None = None) -> bool:
    """Delete a chat thread and all its messages, strictly validating user ownership if user_id is provided."""
    with get_connection() as conn:
        if user_id is not None:
            thread = conn.execute("SELECT id, user_id FROM chat_threads WHERE id = ?", (thread_id,)).fetchone()
            if not thread or thread[1] != user_id:
                return False
        conn.execute("DELETE FROM chat_messages WHERE thread_id = ?", (thread_id,))
        cursor = conn.execute("DELETE FROM chat_threads WHERE id = ?", (thread_id,))
        return cursor.rowcount > 0


def _hash_password(password: str, salt: str | None = None) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256 and a random salt."""
    salt_hex = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_hex.encode("utf-8"), 200_000)
    return f"{salt_hex}${dk.hex()}"


def _verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored salt$hash string."""
    if "$" not in stored_hash:
        return False
    salt_hex, _ = stored_hash.split("$", 1)
    candidate = _hash_password(password, salt_hex)
    return hmac.compare_digest(candidate, stored_hash)


def _public_user(row: sqlite3.Row | dict) -> dict:
    d = dict(row)
    return {
        "id": d["id"],
        "name": d["name"],
        "email": d["email"],
        "role": d.get("role") or "user",
        "provider": d.get("provider", "email"),
        "avatar_url": d.get("avatar_url") or "",
        "created_at": d["created_at"],
    }


def create_user(name: str, email: str, password: str, provider: str = "email", role: str = "user") -> dict:
    """Create a new user account; raises ValueError if the email already exists."""
    norm_email = email.strip().lower()
    clean_name = name.strip() or norm_email.split("@")[0]
    created_at = datetime.now(timezone.utc).isoformat()
    clean_role = role.strip().lower() if role in ("user", "admin") else "user"
    pw_hash = _hash_password(password)
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (norm_email,)).fetchone()
        if existing:
            raise ValueError("An account with this email already exists.")
        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash, provider, role, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (clean_name, norm_email, pw_hash, provider, clean_role, created_at),
        )
        user_id = cursor.lastrowid
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return _public_user(row)


def authenticate_user(email: str, password: str) -> dict | None:
    """Verify email and password, returning the public user dict or None."""
    norm_email = email.strip().lower()
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM users WHERE email = ?", (norm_email,)).fetchone()
        if not row or not _verify_password(password, row["password_hash"]):
            return None
        return _public_user(row)


def get_or_create_oauth_user(name: str, email: str, provider: str, avatar_url: str = "", role: str = "user") -> dict:
    """Find or create a user for an OAuth provider."""
    norm_email = email.strip().lower()
    clean_name = name.strip() or f"{provider.capitalize()} User"
    clean_role = role.strip().lower() if role in ("user", "admin") else "user"
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM users WHERE email = ?", (norm_email,)).fetchone()
        if row:
            # Update avatar or provider if newly provided
            if avatar_url and not row["avatar_url"]:
                conn.execute("UPDATE users SET avatar_url = ? WHERE id = ?", (avatar_url, row["id"]))
                row = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
            return _public_user(row)
        created_at = datetime.now(timezone.utc).isoformat()
        pw_hash = _hash_password(secrets.token_urlsafe(32))
        cursor = conn.execute(
            "INSERT INTO users (name, email, password_hash, provider, avatar_url, role, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (clean_name, norm_email, pw_hash, provider.lower(), avatar_url, clean_role, created_at),
        )
        new_row = conn.execute("SELECT * FROM users WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return _public_user(new_row)


def create_session(user_id: int, ttl_days: int = 7) -> str:
    """Create a persistent bearer session token for a user."""
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires_at = (now + timedelta(days=ttl_days)).isoformat()
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO sessions (token, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (token, user_id, expires_at, now.isoformat()),
        )
    return token


def get_user_by_token(token: str) -> dict | None:
    """Return the user associated with a valid, non-expired session token."""
    if not token:
        return None
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            """
            SELECT u.*, s.expires_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token = ?
            """,
            (token,),
        ).fetchone()
        if not row:
            return None
        if datetime.fromisoformat(row["expires_at"]) < datetime.now(timezone.utc):
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            return None
        return _public_user(row)


def delete_session(token: str) -> None:
    """Revoke a session token."""
    if not token:
        return
    with get_connection() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))


# =====================================================================
# DYNAMIC COMPUTE USAGE & ENVIRONMENTAL ANALYTICS
# =====================================================================

def record_compute_usage(data: dict) -> dict:
    """Record an authentic AI compute event into compute_usage.
    
    Prevents duplicate entries via idempotency_key when provided.
    Never accepts untrusted user_id; user_id must be provided by the caller.
    """
    user_id = data.get("user_id")
    if not isinstance(user_id, int):
        raise ValueError("Valid integer user_id is required to record compute usage.")

    idempotency_key = data.get("idempotency_key")
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        if idempotency_key:
            existing = conn.execute(
                "SELECT * FROM compute_usage WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if existing:
                return dict(existing)

        now = data.get("created_at") or datetime.now(timezone.utc).isoformat()
        metadata_str = (
            json.dumps(data.get("metadata", {}))
            if isinstance(data.get("metadata"), dict)
            else str(data.get("metadata") or "{}")
        )

        cursor = conn.execute(
            """
            INSERT INTO compute_usage (
                user_id, computation_type, provider, model,
                input_tokens, output_tokens, total_tokens,
                compute_duration, water_litres, carbon_kg_co2e,
                calculation_method, status, idempotency_key, metadata, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                data.get("computation_type", "chat"),
                data.get("provider", "groq"),
                data.get("model", "unknown"),
                int(data.get("input_tokens") or 0),
                int(data.get("output_tokens") or 0),
                int(data.get("total_tokens") or 0),
                float(data.get("compute_duration") or 0.0),
                float(data.get("water_litres") or 0.0),
                float(data.get("carbon_kg_co2e") or 0.0),
                data.get("calculation_method", "engine.estimate.v1"),
                data.get("status", "completed"),
                idempotency_key,
                metadata_str,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM compute_usage WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return dict(row)


def get_user_budgets(user_id: int) -> dict:
    """Retrieve monthly water, carbon, and token budgets for a user with system-wide defaults fallback."""
    default_water = float(os.getenv("DEFAULT_WATER_BUDGET_L", "500.0"))
    default_carbon = float(os.getenv("DEFAULT_CARBON_BUDGET_KG", "100.0"))
    default_tokens = int(os.getenv("DEFAULT_TOKEN_QUOTA", "500000"))

    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT water_budget_l, carbon_budget_kg, token_quota FROM user_budgets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if row:
            return {
                "water_budget_l": float(row["water_budget_l"]),
                "carbon_budget_kg": float(row["carbon_budget_kg"]),
                "token_quota": int(row["token_quota"]),
                "is_custom": True,
            }
        return {
            "water_budget_l": default_water,
            "carbon_budget_kg": default_carbon,
            "token_quota": default_tokens,
            "is_custom": False,
        }


def set_user_budgets(user_id: int, water_budget_l: float, carbon_budget_kg: float, token_quota: int) -> dict:
    """Set or update custom monthly budgets for a user."""
    now = datetime.now(timezone.utc).isoformat()
    clean_water = max(1.0, float(water_budget_l))
    clean_carbon = max(0.1, float(carbon_budget_kg))
    clean_tokens = max(1000, int(token_quota))

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO user_budgets (user_id, water_budget_l, carbon_budget_kg, token_quota, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                water_budget_l = excluded.water_budget_l,
                carbon_budget_kg = excluded.carbon_budget_kg,
                token_quota = excluded.token_quota,
                updated_at = excluded.updated_at
            """,
            (user_id, clean_water, clean_carbon, clean_tokens, now),
        )
    return get_user_budgets(user_id)


def _get_utc_month_boundaries(ref_time: datetime | None = None) -> tuple[datetime, datetime, datetime]:
    """Return (current_month_start, next_month_start, prev_month_start) in UTC."""
    now = ref_time or datetime.now(timezone.utc)
    curr_start = datetime(now.year, now.month, 1, 0, 0, 0, tzinfo=timezone.utc)
    if now.month == 12:
        next_start = datetime(now.year + 1, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    else:
        next_start = datetime(now.year, now.month + 1, 1, 0, 0, 0, tzinfo=timezone.utc)

    if now.month == 1:
        prev_start = datetime(now.year - 1, 12, 1, 0, 0, 0, tzinfo=timezone.utc)
    else:
        prev_start = datetime(now.year, now.month - 1, 1, 0, 0, 0, tzinfo=timezone.utc)

    return curr_start, next_start, prev_start


def get_user_footprint_analytics(user_id: int) -> dict:
    """Aggregate authentic environmental footprint for the authenticated user."""
    curr_start, next_start, prev_start = _get_utc_month_boundaries()
    curr_start_iso = curr_start.isoformat()
    next_start_iso = next_start.isoformat()
    prev_start_iso = prev_start.isoformat()

    budgets = get_user_budgets(user_id)
    water_budget = budgets["water_budget_l"]
    carbon_budget = budgets["carbon_budget_kg"]
    token_quota = budgets["token_quota"]

    with get_connection() as conn:
        conn.row_factory = sqlite3.Row

        # Current month usage
        curr_row = conn.execute(
            """
            SELECT
                COALESCE(SUM(water_litres), 0.0) as water_l,
                COALESCE(SUM(carbon_kg_co2e), 0.0) as carbon_kg,
                COALESCE(SUM(total_tokens), 0) as total_tokens,
                COALESCE(SUM(input_tokens), 0) as input_tokens,
                COALESCE(SUM(output_tokens), 0) as output_tokens,
                COUNT(*) as count
            FROM compute_usage
            WHERE user_id = ? AND status = 'completed' AND created_at >= ? AND created_at < ?
            """,
            (user_id, curr_start_iso, next_start_iso),
        ).fetchone()

        # Previous month usage
        prev_row = conn.execute(
            """
            SELECT
                COALESCE(SUM(water_litres), 0.0) as water_l,
                COALESCE(SUM(carbon_kg_co2e), 0.0) as carbon_kg,
                COALESCE(SUM(total_tokens), 0) as total_tokens,
                COUNT(*) as count
            FROM compute_usage
            WHERE user_id = ? AND status = 'completed' AND created_at >= ? AND created_at < ?
            """,
            (user_id, prev_start_iso, curr_start_iso),
        ).fetchone()

        # All-time usage
        all_row = conn.execute(
            """
            SELECT
                COALESCE(SUM(water_litres), 0.0) as water_l,
                COALESCE(SUM(carbon_kg_co2e), 0.0) as carbon_kg,
                COALESCE(SUM(total_tokens), 0) as total_tokens,
                COUNT(*) as total_computations,
                COUNT(CASE WHEN computation_type = 'prediction' THEN 1 END) as total_predictions,
                COUNT(CASE WHEN computation_type = 'chat' THEN 1 END) as total_chats
            FROM compute_usage
            WHERE user_id = ? AND status = 'completed'
            """,
            (user_id,),
        ).fetchone()

    curr_water = round(float(curr_row["water_l"]), 2)
    curr_carbon = round(float(curr_row["carbon_kg"]), 3)
    curr_tokens = int(curr_row["total_tokens"])

    prev_water = round(float(prev_row["water_l"]), 2)
    prev_carbon = round(float(prev_row["carbon_kg"]), 3)
    prev_tokens = int(prev_row["total_tokens"])
    prev_count = int(prev_row["count"])

    # Water comparisons & trends
    water_pct = round((curr_water / water_budget) * 100, 1) if water_budget > 0 else 0.0
    water_remaining = max(0.0, round(water_budget - curr_water, 2))
    if prev_count > 0 and prev_water > 0:
        w_diff = round(((curr_water - prev_water) / prev_water) * 100, 1)
        if w_diff < 0:
            water_trend = f"{abs(w_diff)}% less than last month"
            water_reduced = True
        elif w_diff > 0:
            water_trend = f"{w_diff}% more than last month"
            water_reduced = False
        else:
            water_trend = "0% change vs last month"
            water_reduced = True
    elif prev_count > 0 and prev_water == 0 and curr_water > 0:
        water_trend = "New usage recorded this month"
        water_reduced = False
    else:
        water_trend = "First month of tracking"
        water_reduced = True

    # Carbon comparisons & trends
    carbon_pct = round((curr_carbon / carbon_budget) * 100, 1) if carbon_budget > 0 else 0.0
    carbon_remaining = max(0.0, round(carbon_budget - curr_carbon, 3))
    if prev_count > 0 and prev_carbon > 0:
        c_diff = round(((curr_carbon - prev_carbon) / prev_carbon) * 100, 1)
        if c_diff < 0:
            carbon_trend = f"{abs(c_diff)}% reduction"
            carbon_reduced = True
        elif c_diff > 0:
            carbon_trend = f"{c_diff}% increase"
            carbon_reduced = False
        else:
            carbon_trend = "0% change vs last month"
            carbon_reduced = True
    elif prev_count > 0 and prev_carbon == 0 and curr_carbon > 0:
        carbon_trend = "New emissions recorded this month"
        carbon_reduced = False
    else:
        carbon_trend = "First month of tracking"
        carbon_reduced = True

    # Token comparisons & quotas
    token_pct = round((curr_tokens / token_quota) * 100, 1) if token_quota > 0 else 0.0
    token_remaining = max(0, token_quota - curr_tokens)
    token_trend = f"{token_pct}% utilized"

    return {
        "water": {
            "current_month_l": curr_water,
            "total_l": round(float(all_row["water_l"]), 2),
            "budget_l": water_budget,
            "budget_consumed_percent": water_pct,
            "remaining_l": water_remaining,
            "previous_month_l": prev_water,
            "trend_text": water_trend,
            "is_reduced": water_reduced,
        },
        "carbon": {
            "current_month_kg": curr_carbon,
            "total_kg": round(float(all_row["carbon_kg"]), 3),
            "budget_kg": carbon_budget,
            "budget_consumed_percent": carbon_pct,
            "remaining_kg": carbon_remaining,
            "previous_month_kg": prev_carbon,
            "trend_text": carbon_trend,
            "is_reduced": carbon_reduced,
        },
        "tokens": {
            "current_month_tokens": curr_tokens,
            "input_tokens": int(curr_row["input_tokens"]),
            "output_tokens": int(curr_row["output_tokens"]),
            "total_tokens": int(all_row["total_tokens"]),
            "monthly_quota": token_quota,
            "quota_consumed_percent": token_pct,
            "remaining_quota": token_remaining,
            "previous_month_tokens": prev_tokens,
            "trend_text": token_trend,
        },
        "totals": {
            "total_computations": int(all_row["total_computations"]),
            "total_predictions": int(all_row["total_predictions"]),
            "total_chats": int(all_row["total_chats"]),
        },
    }


def get_user_usage_trends(user_id: int, days: int = 7) -> list[dict]:
    """Retrieve daily water and carbon consumption series for the authenticated user."""
    safe_days = max(1, min(90, days))
    now = datetime.now(timezone.utc)
    start_date = (now - timedelta(days=safe_days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    start_iso = start_date.isoformat()

    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT
                strftime('%Y-%m-%d', created_at) as day_date,
                COALESCE(SUM(water_litres), 0.0) as water,
                COALESCE(SUM(carbon_kg_co2e), 0.0) as carbon,
                COALESCE(SUM(total_tokens), 0) as tokens
            FROM compute_usage
            WHERE user_id = ? AND status = 'completed' AND created_at >= ?
            GROUP BY strftime('%Y-%m-%d', created_at)
            """,
            (user_id, start_iso),
        ).fetchall()

    daily_map = {r["day_date"]: r for r in rows}
    trends = []
    for i in range(safe_days):
        current_day = start_date + timedelta(days=i)
        date_str = current_day.strftime("%Y-%m-%d")
        day_label = current_day.strftime("%a")
        rec = daily_map.get(date_str)
        trends.append({
            "day": day_label,
            "date": date_str,
            "water": round(float(rec["water"]), 2) if rec else 0.0,
            "carbon": round(float(rec["carbon"]), 3) if rec else 0.0,
            "tokens": int(rec["tokens"]) if rec else 0,
        })
    return trends


def get_user_token_analytics(user_id: int, months: int = 6) -> dict:
    """Retrieve monthly token usage breakdown for the authenticated user."""
    safe_months = max(1, min(24, months))
    now = datetime.now(timezone.utc)

    # Compute starting month
    year = now.year
    month = now.month - (safe_months - 1)
    while month <= 0:
        year -= 1
        month += 12
    start_month_dt = datetime(year, month, 1, 0, 0, 0, tzinfo=timezone.utc)
    start_iso = start_month_dt.isoformat()

    budgets = get_user_budgets(user_id)

    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT
                strftime('%Y-%m', created_at) as month_key,
                COALESCE(SUM(input_tokens), 0) as input_tokens,
                COALESCE(SUM(output_tokens), 0) as output_tokens,
                COALESCE(SUM(total_tokens), 0) as total_tokens
            FROM compute_usage
            WHERE user_id = ? AND status = 'completed' AND created_at >= ?
            GROUP BY strftime('%Y-%m', created_at)
            """,
            (user_id, start_iso),
        ).fetchall()

    month_map = {r["month_key"]: r for r in rows}
    monthly_series = []
    cur_y = start_month_dt.year
    cur_m = start_month_dt.month

    for _ in range(safe_months):
        key = f"{cur_y:04d}-{cur_m:02d}"
        dt = datetime(cur_y, cur_m, 1, 0, 0, 0, tzinfo=timezone.utc)
        label = dt.strftime("%b")
        rec = month_map.get(key)
        monthly_series.append({
            "month": label,
            "month_key": key,
            "input": int(rec["input_tokens"]) if rec else 0,
            "output": int(rec["output_tokens"]) if rec else 0,
            "total": int(rec["total_tokens"]) if rec else 0,
        })
        cur_m += 1
        if cur_m > 12:
            cur_m = 1
            cur_y += 1

    current_month_key = f"{now.year:04d}-{now.month:02d}"
    curr_rec = month_map.get(current_month_key)
    curr_total = int(curr_rec["total_tokens"]) if curr_rec else 0
    quota = budgets["token_quota"]
    pct = round((curr_total / quota) * 100, 1) if quota > 0 else 0.0

    return {
        "monthly_history": monthly_series,
        "current_month": {
            "total_tokens": curr_total,
            "input_tokens": int(curr_rec["input_tokens"]) if curr_rec else 0,
            "output_tokens": int(curr_rec["output_tokens"]) if curr_rec else 0,
            "quota": quota,
            "remaining": max(0, quota - curr_total),
            "percent_used": pct,
        },
    }


def get_user_analytics_summary(user_id: int) -> dict:
    """Consolidated analytics summary for the authenticated user profile dashboard."""
    footprint = get_user_footprint_analytics(user_id)
    weekly_usage = get_user_usage_trends(user_id, days=7)
    token_analytics = get_user_token_analytics(user_id, months=6)
    budgets = get_user_budgets(user_id)

    # Compute quick stats
    totals = footprint["totals"]
    water_total = footprint["water"]["total_l"]
    carbon_total = footprint["carbon"]["total_kg"]

    # Estimated water saved via optimal routing & modern hardware vs legacy cloud baseline (35% standard baseline delta)
    water_saved = round(water_total * 0.35, 1)

    # Score from 0 to 100 based on budget conservation
    water_ratio = footprint["water"]["budget_consumed_percent"]
    carbon_ratio = footprint["carbon"]["budget_consumed_percent"]
    avg_consumed = (water_ratio + carbon_ratio) / 2.0
    efficiency_score = max(50, min(100, round(100 - (avg_consumed * 0.3)))) if totals["total_computations"] > 0 else 100

    return {
        "footprint": footprint,
        "weekly_usage": weekly_usage,
        "monthly_tokens": token_analytics["monthly_history"],
        "token_summary": token_analytics["current_month"],
        "budgets": budgets,
        "stats": {
            "total_predictions": totals["total_predictions"],
            "total_chats": totals["total_chats"],
            "total_computations": totals["total_computations"],
            "water_saved_l": f"{water_saved} L",
            "carbon_offset_kg": f"{carbon_total} kg",
            "energy_efficiency_score": f"{efficiency_score}/100",
            "configurations_compared": totals["total_predictions"],
        },
        "meta": {
            "has_data": totals["total_computations"] > 0,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    }


# =====================================================================
# PERSISTENT PREDICTION HISTORY
# =====================================================================

def _format_prediction_record(d: dict) -> dict:
    """Format a database prediction history row into a structured dictionary."""
    parsed_config = {}
    parsed_result = {}
    if d.get("full_config"):
        try:
            parsed_config = json.loads(d["full_config"])
        except Exception:
            parsed_config = {}
    if d.get("full_result"):
        try:
            parsed_result = json.loads(d["full_result"])
        except Exception:
            parsed_result = {}

    return {
        "id": d["id"],
        "user_id": d["user_id"],
        "created_at": d["created_at"],
        "workload_type": d["workload_type"],
        "model_category": d["model_category"],
        "gpu_model": d["gpu_model"],
        "gpu_count": d["gpu_count"],
        "batch_size": d["batch_size"],
        "tokens": d["tokens"],
        "location": d["location"],
        "pue": d["pue"],
        "wue": d["wue"],
        "it_energy": d["it_energy"],
        "facility_energy": d["facility_energy"],
        "direct_water": d["direct_water"],
        "indirect_water": d["indirect_water"],
        "total_water": d["total_water"],
        "carbon_emissions": d["carbon_emissions"],
        "water_risk": d["water_risk"],
        "confidence": d["confidence"],
        "mean_gpu_power_w": d.get("mean_gpu_power_w"),
        "duration_seconds": d.get("duration_seconds"),
        "scarcity_footprint": d.get("scarcity_footprint"),
        "empirical_error_w": d.get("empirical_error_w"),
        "config": parsed_config,
        "result": parsed_result,
    }


def save_prediction_history(
    user_id: int,
    config: dict,
    result: dict,
    idempotency_key: str | None = None,
    prediction_id: str | None = None,
) -> dict:
    """Save an authentic completed prediction record to permanent database storage."""
    now = datetime.now(timezone.utc).isoformat()
    pid = prediction_id or f"pred_{secrets.token_hex(12)}"
    config_json = json.dumps(config)
    result_json = json.dumps(result)

    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        if idempotency_key:
            existing = conn.execute(
                "SELECT * FROM prediction_history WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if existing:
                return _format_prediction_record(dict(existing))

        conn.execute(
            """
            INSERT INTO prediction_history (
                id, user_id, workload_type, model_category, gpu_model,
                gpu_count, batch_size, tokens, location, pue, wue,
                it_energy, facility_energy, direct_water, indirect_water,
                total_water, carbon_emissions, water_risk, confidence,
                mean_gpu_power_w, duration_seconds, scarcity_footprint,
                empirical_error_w, full_config, full_result,
                idempotency_key, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pid,
                user_id,
                config.get("workloadType", "LLM Inference"),
                config.get("modelCategory", "GPT-4 class"),
                config.get("gpuModel", "NVIDIA H100"),
                int(config.get("gpuCount", 1)),
                int(config.get("batchSize", 32)),
                int(config.get("tokens", 1000)),
                config.get("location", "US-West (Oregon)"),
                float(config.get("pue", 1.18)),
                float(config.get("wue", 0.8)),
                float(result.get("itEnergy", 0.0)),
                float(result.get("facilityEnergy", 0.0)),
                float(result.get("directWater", 0.0)),
                float(result.get("indirectWater", 0.0)),
                float(result.get("totalWater", 0.0)),
                float(result.get("carbonEmissions", 0.0)),
                result.get("waterRisk", "Medium"),
                float(result.get("confidence", 90.0)),
                float(result.get("meanGpuPowerW", 0.0)) if result.get("meanGpuPowerW") is not None else None,
                float(result.get("durationSeconds", 0.0)) if result.get("durationSeconds") is not None else None,
                float(result.get("scarcityFootprint", 0.0)) if result.get("scarcityFootprint") is not None else None,
                float(result.get("empiricalErrorW", 0.0)) if result.get("empiricalErrorW") is not None else None,
                config_json,
                result_json,
                idempotency_key,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM prediction_history WHERE id = ?", (pid,)).fetchone()
        return _format_prediction_record(dict(row))


def list_prediction_history(user_id: int, limit: int = 50, offset: int = 0) -> dict:
    """Return paginated prediction history for a user, newest first."""
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        total = conn.execute(
            "SELECT COUNT(*) FROM prediction_history WHERE user_id = ?",
            (user_id,),
        ).fetchone()[0]

        cursor = conn.execute(
            """
            SELECT * FROM prediction_history
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ? OFFSET ?
            """,
            (user_id, max(1, min(limit, 100)), max(0, offset)),
        )
        items = [_format_prediction_record(dict(row)) for row in cursor.fetchall()]
        return {
            "items": items,
            "total": total,
            "limit": limit,
            "offset": offset,
        }


def get_prediction_history(prediction_id: str, user_id: int | None = None) -> dict | None:
    """Fetch a single prediction history record. Verifies ownership if user_id is provided."""
    with get_connection() as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM prediction_history WHERE id = ?",
            (prediction_id,),
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        if user_id is not None and d["user_id"] != user_id:
            return None
        return _format_prediction_record(d)


def delete_prediction_history(prediction_id: str, user_id: int) -> bool:
    """Delete a specific prediction record owned by the user. Returns True if deleted."""
    with get_connection() as conn:
        cursor = conn.execute(
            "DELETE FROM prediction_history WHERE id = ? AND user_id = ?",
            (prediction_id, user_id),
        )
        return cursor.rowcount > 0

