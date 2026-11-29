import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone


def _get_db_path() -> str:
    """Return database file path from environment variable or default."""
    if os.getenv("DB_PATH"):
        return os.getenv("DB_PATH")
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
