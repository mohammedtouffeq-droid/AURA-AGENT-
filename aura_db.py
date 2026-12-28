"""
===================================================================================
                     AURA AGENT - MULTI-USER SECURE DATABASE
===================================================================================
Enterprise-grade SQLite / LibSQL database supporting:
- Multi-user authentication (scrypt password hashing + constant-time verification)
- Per-connection SQLite foreign-key enforcement (PRAGMA foreign_keys = ON)
- Database-backed distributed login rate limiting
- Isolated user workspaces, conversation threads, pinned sessions
- Per-user long-term memory vault & credential-free signed workspace backups
- Account password rotation, account deletion, and token-gated admin bootstrap
===================================================================================
"""

import base64
import datetime
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def _resolve_db_path() -> Path:
    custom_path = os.environ.get("AURA_PERSISTENT_DB_PATH", "").strip()
    if custom_path:
        return Path(custom_path)
    default_dir = Path(__file__).resolve().parent
    if os.environ.get("VERCEL") or not os.access(default_dir, os.W_OK):
        return Path(tempfile.gettempdir()) / "aura_workspace.db"
    return default_dir / "aura_workspace.db"


DB_PATH = _resolve_db_path()


def _resolve_projects_root() -> Path:
    default_dir = Path(__file__).resolve().parent
    if os.environ.get("VERCEL") or not os.access(default_dir, os.W_OK):
        base = Path(tempfile.gettempdir()) / "aura_workspace" / "projects"
    else:
        base = default_dir / "workspace" / "projects"
    base.mkdir(parents=True, exist_ok=True)
    return base


# Ephemeral / per-installation secret management (never falls back to a public constant)
_RUNTIME_SECRETS_CACHE: Dict[str, str] = {}


def _resolve_shared_deployment_seed(include_legacy_url: bool = False) -> str:
    """
    Combines shared immutable deployment runtime env vars that are identical across
    all serverless containers of a deployment (returns '' if none exist).
    Excludes volatile `VERCEL_PROJECT_PRODUCTION_URL` by default so custom domain
    changes never invalidate lifetime login proofs or sessions.
    Database connection settings (TURSO_* / AURA_DATABASE_URL) are intentionally
    excluded so attaching or rotating a durable database never logs users out or
    makes their encrypted vault keys undecryptable.
    """
    env_keys = [
        "AURA_SESSION_SECRET",
        "AURA_VAULT_SECRET",
        "AURA_CSRF_SECRET",
        "GEMINI_API_KEY",
        "VERCEL_PROJECT_ID",
        "VERCEL_ORG_ID",
        "VERCEL_GIT_REPO_ID",
    ]
    if include_legacy_url:
        env_keys.append("VERCEL_PROJECT_PRODUCTION_URL")
    parts = [f"{k}={os.environ.get(k, '').strip()}" for k in env_keys if os.environ.get(k, "").strip()]
    if not parts:
        return ""
    return "|".join(parts)


def _get_legacy_vault_secret_candidates() -> List[str]:
    """Optional legacy deployment seeds so proofs minted prior to custom-domain migration still verify."""
    if not os.environ.get("VERCEL"):
        return []
    if os.environ.get("AURA_VAULT_SECRET", "").strip():
        return []
    cur_seed = _resolve_shared_deployment_seed(include_legacy_url=False)
    leg_seed = _resolve_shared_deployment_seed(include_legacy_url=True)
    if leg_seed and leg_seed != cur_seed:
        return [hashlib.sha256(f"aura-v2:vault_secret:{leg_seed}".encode("utf-8")).hexdigest()]
    return []


def _get_or_create_secret(env_name: str, key_name: str) -> str:
    env_val = os.environ.get(env_name, "").strip()
    if env_val:
        return env_val

    if os.environ.get("VERCEL"):
        shared_seed = _resolve_shared_deployment_seed()
        if shared_seed:
            return hashlib.sha256(f"aura-v2:{key_name}:{shared_seed}".encode("utf-8")).hexdigest()

    if key_name in _RUNTIME_SECRETS_CACHE:
        return _RUNTIME_SECRETS_CACHE[key_name]

    # On non-serverless local installations, persist random 256-bit secret next to DB_PATH
    if not os.environ.get("VERCEL"):
        secret_file = DB_PATH.parent / ".aura_local_secrets.json"
        try:
            data: Dict[str, str] = {}
            if secret_file.exists():
                data = json.loads(secret_file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get(key_name) and len(data[key_name]) >= 32:
                _RUNTIME_SECRETS_CACHE[key_name] = data[key_name]
                return data[key_name]
            generated = secrets.token_hex(32)
            data[key_name] = generated
            secret_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
            try:
                os.chmod(secret_file, 0o600)
            except OSError:
                pass
            _RUNTIME_SECRETS_CACHE[key_name] = generated
            return generated
        except OSError:
            pass

    generated = secrets.token_hex(32)
    _RUNTIME_SECRETS_CACHE[key_name] = generated
    return generated


def is_persistent_storage_configured() -> bool:
    """
    Returns True only when backed by durable storage:
    - External cloud database via AURA_DATABASE_URL / TURSO_DATABASE_URL, OR
    - Explicit persistent volume path via AURA_PERSISTENT_DB_PATH, OR
    - Local writable non-serverless filesystem (when not running in Vercel serverless).
    Never claims /tmp SQLite on Vercel is persistent.
    """
    if os.environ.get("AURA_DATABASE_URL", "").strip() or os.environ.get("TURSO_DATABASE_URL", "").strip():
        return True
    if os.environ.get("AURA_PERSISTENT_DB_PATH", "").strip():
        return True
    if os.environ.get("VERCEL"):
        return False
    default_dir = Path(__file__).resolve().parent
    return os.access(default_dir, os.W_OK)


def get_storage_status() -> Dict[str, Any]:
    """Returns honest metadata about the active database storage layer."""
    remote_url = os.environ.get("AURA_DATABASE_URL", "").strip() or os.environ.get("TURSO_DATABASE_URL", "").strip()
    custom_path = os.environ.get("AURA_PERSISTENT_DB_PATH", "").strip()
    if remote_url:
        return {
            "persistent": True,
            "mode": "persistent_cloud_db",
            "engine": "libsql_remote",
            "production_accounts_available": True,
            "message": "Connected to persistent cloud database."
        }
    if custom_path:
        return {
            "persistent": True,
            "mode": "persistent_volume_sqlite",
            "engine": "sqlite3",
            "production_accounts_available": True,
            "message": "Using configured persistent volume database."
        }
    if os.environ.get("VERCEL"):
        vault_configured = bool(os.environ.get("AURA_VAULT_SECRET", "").strip())
        shared_seed_active = bool(_resolve_shared_deployment_seed())
        return {
            "persistent": False,
            "mode": "serverless_ephemeral_sqlite",
            "engine": "sqlite3_ephemeral",
            "production_accounts_available": True,
            "vault_sync_enabled": vault_configured,
            "history_sync_enabled": True,
            "stateless_session_sync": shared_seed_active,
            "message": "Serverless SQLite (/tmp is ephemeral across cold starts; configure TURSO_DATABASE_URL for durable multi-instance persistence)."
        }
    return {
        "persistent": True,
        "mode": "persistent_local_sqlite",
        "engine": "sqlite3",
        "production_accounts_available": True,
        "message": "Saved in local persistent SQLite workspace database."
    }


class _RemoteLibSQLCursor:
    """DB-API 2.0 compatible cursor wrapper for Turso / LibSQL HTTP v2 pipeline API."""
    def __init__(self, conn: "_RemoteLibSQLConnection"):
        self.conn = conn
        self._rows: List[Dict[str, Any]] = []
        self._pos = 0
        self.lastrowid: Optional[int] = None
        self.rowcount: int = 0

    @staticmethod
    def _convert_arg(val: Any) -> Dict[str, Any]:
        if val is None:
            return {"type": "null"}
        if isinstance(val, bool):
            return {"type": "integer", "value": "1" if val else "0"}
        if isinstance(val, int):
            return {"type": "integer", "value": str(val)}
        if isinstance(val, float):
            return {"type": "float", "value": val}
        return {"type": "text", "value": str(val)}

    def execute(self, sql: str, params: Tuple[Any, ...] = ()):
        stmt: Dict[str, Any] = {"sql": sql}
        if params:
            stmt["args"] = [self._convert_arg(p) for p in params]

        is_write = not sql.lstrip().upper().startswith(("SELECT", "PRAGMA"))
        if is_write and self.conn.buffer_writes:
            self.conn._pending_stmts.append(stmt)
            # Flush immediately if lastrowid is needed on INSERT INTO users
            if "INSERT INTO USERS" not in sql.upper():
                self.rowcount = 1
                return self
            self.conn.commit()
            self.lastrowid = self.conn._last_insert_id
            self.rowcount = self.conn._last_rowcount
            return self

        res = self.conn._send_pipeline([stmt])
        cols = [c.get("name") for c in res.get("cols", [])]
        raw_rows = res.get("rows", [])
        self._rows = []
        for r in raw_rows:
            row_dict = {}
            for idx, col_name in enumerate(cols):
                cell = r[idx]
                ctype = cell.get("type")
                cval = cell.get("value")
                if ctype == "null":
                    row_dict[col_name] = None
                elif ctype == "integer":
                    row_dict[col_name] = int(cval) if cval is not None else 0
                elif ctype == "float":
                    row_dict[col_name] = float(cval) if cval is not None else 0.0
                else:
                    row_dict[col_name] = cval
            self._rows.append(row_dict)
        self._pos = 0
        last_id = res.get("last_insert_rowid")
        self.lastrowid = int(last_id) if last_id is not None else None
        self.rowcount = int(res.get("affected_row_count", 0))
        return self

    def fetchone(self):
        if self._pos < len(self._rows):
            r = self._rows[self._pos]
            self._pos += 1
            return r
        return None

    def fetchall(self):
        rem = self._rows[self._pos:]
        self._pos = len(self._rows)
        return rem


class _RemoteLibSQLConnection:
    """Supports atomic batched pipeline commits over LibSQL HTTP v2."""
    def __init__(self, url: str, auth_token: str):
        clean = url.rstrip("/")
        if clean.startswith("libsql://"):
            clean = "https://" + clean[len("libsql://"):]
        if not clean.endswith("/v2/pipeline"):
            clean = clean + "/v2/pipeline"
        self.url = clean
        self.auth_token = auth_token
        self.buffer_writes = False
        self._pending_stmts: List[Dict[str, Any]] = []
        self._last_insert_id: Optional[int] = None
        self._last_rowcount: int = 0

    def _send_pipeline(self, stmts: List[Dict[str, Any]], transactional: bool = False) -> Dict[str, Any]:
        reqs: List[Dict[str, Any]] = []
        if transactional and len(stmts) > 1:
            reqs.append({"type": "execute", "stmt": {"sql": "BEGIN IMMEDIATE"}})
        for s in stmts:
            reqs.append({"type": "execute", "stmt": s})
        if transactional and len(stmts) > 1:
            reqs.append({"type": "execute", "stmt": {"sql": "COMMIT"}})
        reqs.append({"type": "close"})

        payload = json.dumps({"requests": reqs}).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"
        req = urllib.request.Request(self.url, data=payload, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=15) as resp:  # nosec B310 - HTTPS Turso LibSQL endpoint
            data = json.loads(resp.read().decode("utf-8"))

        last_res: Dict[str, Any] = {}
        for item in data.get("results", []):
            if item.get("type") == "error":
                err_msg = item.get("error", {}).get("message", "LibSQL execution error")
                if "UNIQUE constraint failed" in err_msg:
                    raise sqlite3.IntegrityError(err_msg)
                raise sqlite3.OperationalError(err_msg)
            if item.get("type") == "ok" and "response" in item:
                r = item["response"].get("result")
                if isinstance(r, dict):
                    last_res = r
        return last_res

    def cursor(self):
        return _RemoteLibSQLCursor(self)

    def commit(self):
        if not self._pending_stmts:
            return
        stmts = list(self._pending_stmts)
        self._pending_stmts.clear()
        res = self._send_pipeline(stmts, transactional=True)
        lid = res.get("last_insert_rowid")
        self._last_insert_id = int(lid) if lid is not None else None
        self._last_rowcount = int(res.get("affected_row_count", 0))

    def close(self):
        self._pending_stmts.clear()


# Scrypt configuration (OWASP standard, zero third-party dependencies)
SCRYPT_N = 16384
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_KEYLEN = 64


def get_connection():
    remote_url = os.environ.get("AURA_DATABASE_URL", "").strip() or os.environ.get("TURSO_DATABASE_URL", "").strip()
    if remote_url:
        auth_token = os.environ.get("AURA_DATABASE_AUTH_TOKEN", "").strip() or os.environ.get("TURSO_AUTH_TOKEN", "").strip()
        return _RemoteLibSQLConnection(remote_url, auth_token)
    conn = sqlite3.connect(DB_PATH, timeout=20.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 12000")
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
    except sqlite3.OperationalError:
        pass
    return conn


def hash_password(password: str, salt: Optional[str] = None) -> Tuple[str, str]:
    """Generates a versioned scrypt hash using salt and constant-time parameters."""
    if not salt:
        salt = secrets.token_hex(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt.encode("utf-8"),
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        maxmem=33554432,
        dklen=SCRYPT_KEYLEN
    )
    hashed = f"scrypt$v1$n={SCRYPT_N},r={SCRYPT_R},p={SCRYPT_P}${derived.hex()}"
    return hashed, salt


def verify_password(password: str, stored_hash: str, salt: str) -> Tuple[bool, bool]:
    """
    Verifies a password against stored hash using constant-time comparison.
    Returns (is_valid, needs_upgrade).
    """
    if stored_hash.startswith("scrypt$v1$"):
        parts = stored_hash.split("$")
        if len(parts) == 4:
            expected_hex = parts[3]
            actual_derived = hashlib.scrypt(
                password.encode("utf-8"),
                salt=salt.encode("utf-8"),
                n=SCRYPT_N,
                r=SCRYPT_R,
                p=SCRYPT_P,
                maxmem=33554432,
                dklen=SCRYPT_KEYLEN
            )
            is_valid = hmac.compare_digest(actual_derived.hex(), expected_hex)
            return is_valid, False
        return False, False
    return False, False


# Database-backed rate limiter (with in-memory fallback if DB table not yet initialized)
_LOGIN_FAILURES: Dict[str, List[float]] = {}
MAX_LOGIN_FAILURES = 5
LOCKOUT_WINDOW_SECONDS = 300  # 5 minutes lockout


def check_login_rate_limit(username: str) -> Tuple[bool, int]:
    uname = username.strip().lower()
    now = time.time()
    cutoff = now - LOCKOUT_WINDOW_SECONDS
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("DELETE FROM login_attempts WHERE failed_at < ?", (cutoff,))
        c.execute("SELECT failed_at FROM login_attempts WHERE username = ? ORDER BY failed_at ASC", (uname,))
        rows = c.fetchall()
        conn.commit()
        conn.close()
        attempts = [float(r["failed_at"] if isinstance(r, (dict, sqlite3.Row)) else r[0]) for r in rows]
    except Exception:
        attempts = [t for t in _LOGIN_FAILURES.get(uname, []) if now - t < LOCKOUT_WINDOW_SECONDS]
        _LOGIN_FAILURES[uname] = attempts

    if len(attempts) >= MAX_LOGIN_FAILURES:
        wait_seconds = int(LOCKOUT_WINDOW_SECONDS - (now - attempts[0]))
        return False, max(1, wait_seconds)
    return True, 0


def record_login_failure(username: str):
    uname = username.strip().lower()
    now = time.time()
    _LOGIN_FAILURES.setdefault(uname, []).append(now)
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("INSERT INTO login_attempts (username, failed_at) VALUES (?, ?)", (uname, now))
        conn.commit()
        conn.close()
    except Exception:
        pass


def clear_login_failures(username: str):
    uname = username.strip().lower()
    _LOGIN_FAILURES.pop(uname, None)
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("DELETE FROM login_attempts WHERE username = ?", (uname,))
        conn.commit()
        conn.close()
    except Exception:
        pass


def validate_password_strength(password: str) -> Tuple[bool, str]:
    if not isinstance(password, str) or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if len(password) > 256:
        return False, "Password must not exceed 256 characters."
    has_letter = any(c.isalpha() for c in password)
    has_digit = any(c.isdigit() for c in password)
    if not (has_letter and has_digit):
        return False, "Password must contain both letters and numbers."
    return True, ""


def init_database():
    conn = get_connection()
    c = conn.cursor()

    if isinstance(conn, _RemoteLibSQLConnection):
        try:
            c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='aura_time_machine'")
            if c.fetchone():
                conn.close()
                return
        except Exception:
            pass

    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            display_name TEXT,
            settings_json TEXT,
            role TEXT DEFAULT 'user',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS auth_sessions (
            token TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            expires_at DATETIME NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS login_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            failed_at REAL NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS threads (
            id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            is_pinned INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            thread_id TEXT NOT NULL,
            user_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            tools_json TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (thread_id) REFERENCES threads(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS user_memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            key TEXT NOT NULL,
            value TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, key),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            company TEXT,
            stack TEXT,
            path TEXT,
            description TEXT,
            is_pinned INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS permission_requests (
            id TEXT PRIMARY KEY,
            user_id INTEGER,
            action_type TEXT NOT NULL,
            target TEXT NOT NULL,
            command TEXT,
            details TEXT,
            risk TEXT NOT NULL,
            status TEXT DEFAULT 'PENDING',
            decision TEXT,
            created_at REAL NOT NULL,
            expires_at REAL NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS aura_project_twin (
            id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            item_type TEXT NOT NULL DEFAULT 'DECISION',
            title TEXT NOT NULL,
            statement TEXT NOT NULL,
            source_provenance TEXT DEFAULT 'Workspace Turn',
            confidence TEXT DEFAULT 'High',
            scope TEXT DEFAULT 'workspace',
            why_remembered TEXT DEFAULT '',
            status TEXT DEFAULT 'active',
            conflict_note TEXT DEFAULT '',
            last_confirmed TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS aura_time_machine (
            checkpoint_id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            action_kind TEXT NOT NULL,
            target_path TEXT NOT NULL,
            summary TEXT NOT NULL,
            risk_level TEXT DEFAULT 'reversible_local',
            before_sha256 TEXT DEFAULT '',
            after_sha256 TEXT DEFAULT '',
            existed_before INTEGER DEFAULT 0,
            before_content TEXT DEFAULT '',
            diff_preview TEXT DEFAULT '',
            status TEXT DEFAULT 'active',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS aura_artifact_mesh (
            artifact_id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            thread_id TEXT DEFAULT 'default',
            artifact_type TEXT NOT NULL,
            title TEXT NOT NULL,
            format TEXT DEFAULT 'markdown',
            content TEXT NOT NULL,
            lineage_json TEXT DEFAULT '{}',
            validation_status TEXT DEFAULT 'verified',
            version INTEGER DEFAULT 1,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS revoked_sessions (
            token_hash TEXT PRIMARY KEY,
            revoked_at REAL NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS chat_quota_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            created_at REAL NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS membership_activations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT NOT NULL,
            key_hash TEXT NOT NULL,
            tier_id TEXT NOT NULL,
            activated_at REAL NOT NULL,
            is_active INTEGER DEFAULT 1,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS user_revocations (
            username TEXT PRIMARY KEY,
            revoked_before REAL NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS subscription_keys (
            key_code TEXT PRIMARY KEY,
            key_hash TEXT NOT NULL UNIQUE,
            tier_id TEXT NOT NULL,
            duration_days INTEGER NOT NULL DEFAULT 20,
            duration_seconds INTEGER,
            timer_mode TEXT DEFAULT 'on_activation',
            is_gift INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active',
            bound_user_id INTEGER,
            bound_username TEXT DEFAULT '',
            activated_at REAL,
            expires_at REAL,
            created_at REAL NOT NULL,
            created_by TEXT DEFAULT 'ig.ahmed.irl',
            note TEXT DEFAULT '',
            renew_count INTEGER NOT NULL DEFAULT 0,
            updated_at REAL NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS admin_audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_username TEXT NOT NULL,
            action TEXT NOT NULL,
            target TEXT DEFAULT '',
            details TEXT DEFAULT '',
            created_at REAL NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS user_reports (
            id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            username TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'bug',
            severity TEXT NOT NULL DEFAULT 'medium',
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            diagnostics_json TEXT DEFAULT '{}',
            status TEXT NOT NULL DEFAULT 'planned',
            action_plan_json TEXT DEFAULT '[]',
            admin_reply TEXT DEFAULT '',
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS mistake_memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            project_scope TEXT DEFAULT 'workspace',
            error_signature TEXT NOT NULL,
            root_cause TEXT NOT NULL,
            verified_fix TEXT NOT NULL,
            prevention_rule TEXT NOT NULL,
            occurrences INTEGER NOT NULL DEFAULT 1,
            resolved_count INTEGER NOT NULL DEFAULT 1,
            last_seen_at REAL NOT NULL,
            created_at REAL NOT NULL,
            UNIQUE(user_id, error_signature),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS system_config (
            key TEXT PRIMARY KEY,
            value_json TEXT NOT NULL DEFAULT '{}',
            updated_at REAL NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS security_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL,
            severity TEXT NOT NULL DEFAULT 'warn',
            ip TEXT DEFAULT '',
            username TEXT DEFAULT '',
            detail TEXT DEFAULT '',
            created_at REAL NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS admin_support_chats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            sender TEXT NOT NULL,
            message TEXT NOT NULL,
            is_read INTEGER DEFAULT 0,
            created_at REAL NOT NULL
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_admin_chats_user ON admin_support_chats (username, created_at)")

    # Schema migrations for existing local SQLite / LibSQL files
    c.execute("PRAGMA table_info(users)")
    user_cols = [(col["name"] if isinstance(col, dict) else col[1]) for col in c.fetchall()]
    for col_name, col_def in (
        ("role", "TEXT DEFAULT 'user'"),
        ("is_banned", "INTEGER DEFAULT 0"),
        ("ban_reason", "TEXT DEFAULT ''"),
        ("banned_at", "REAL"),
        ("last_login_at", "REAL"),
        ("last_seen_at", "REAL"),
        ("login_count", "INTEGER DEFAULT 0"),
        ("last_device", "TEXT DEFAULT ''"),
    ):
        if col_name not in user_cols:
            try:
                c.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}")
            except Exception:
                pass

    c.execute("PRAGMA table_info(subscription_keys)")
    key_cols = [(col["name"] if isinstance(col, dict) else col[1]) for col in c.fetchall()]
    for col_name, col_def in (
        ("duration_seconds", "INTEGER"),
        ("timer_mode", "TEXT DEFAULT 'on_activation'"),
        ("is_gift", "INTEGER DEFAULT 0"),
    ):
        if col_name not in key_cols:
            try:
                c.execute(f"ALTER TABLE subscription_keys ADD COLUMN {col_name} {col_def}")
            except Exception:
                pass

    c.execute("PRAGMA table_info(auth_sessions)")
    existing_cols = [(row["name"] if isinstance(row, dict) else row[1]) for row in c.fetchall()]
    if "expires_at" not in existing_cols:
        try:
            c.execute("ALTER TABLE auth_sessions ADD COLUMN expires_at DATETIME")
        except Exception:
            pass

    conn.commit()
    conn.close()


init_database()


# ===================================================================================
# AUTHENTICATION & ACCOUNT LIFECYCLE API
# ===================================================================================

def _issue_signed_session_token(user_id: int, username: str, display_name: str = "", role: str = "user", ttl_days: int = 30) -> Tuple[str, str]:
    """
    Issues a signed, container-portable session token (`aura_s2.<payload>.<sig>`)
    that stays valid across Vercel multi-container invocations while still supporting
    per-token and per-user revocation in SQLite.
    """
    now_ts = time.time()
    exp_dt = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=ttl_days)
    payload = {
        "v": 2,
        "jti": secrets.token_hex(12),
        "uid": int(user_id),
        "u": str(username).strip().lower(),
        "dn": (str(display_name or username).strip()[:64] or str(username).capitalize()),
        "r": str(role or "user").lower(),
        "iat": round(now_ts, 3),
        "exp": round(exp_dt.timestamp(), 3),
    }
    raw_b64 = base64.urlsafe_b64encode(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).decode("ascii").rstrip("=")
    secret_seed = _get_or_create_secret("AURA_SESSION_SECRET", "session_secret")
    sig = hmac.new(secret_seed.encode("utf-8"), raw_b64.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"aura_s2.{raw_b64}.{sig}", exp_dt.isoformat()


def _verify_signed_session_token(token: str) -> Optional[Dict[str, Any]]:
    if not token or not isinstance(token, str) or not token.startswith("aura_s2."):
        return None
    parts = token.split(".")
    if len(parts) != 3:
        return None
    _, raw_b64, sig = parts
    if not raw_b64 or not sig:
        return None
    secret_seed = _get_or_create_secret("AURA_SESSION_SECRET", "session_secret")
    expected_sig = hmac.new(secret_seed.encode("utf-8"), raw_b64.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_sig, sig):
        return None
    try:
        padded = raw_b64 + "=" * (-len(raw_b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        if not isinstance(payload, dict) or payload.get("v") != 2:
            return None
        if float(payload.get("exp", 0)) < time.time():
            return None
        uname = str(payload.get("u", "")).strip().lower()
        if not uname:
            return None
        return payload
    except Exception:
        return None


def _derive_account_proof_keystream(secret_seed: str, nonce: str, username: str, length: int) -> bytes:
    """Derives a deterministic HMAC-SHA256 stream key for obscuring encrypted client credential proofs."""
    out = bytearray()
    counter = 0
    uname = str(username or "").strip().lower()
    key_bytes = secret_seed.encode("utf-8")
    while len(out) < length:
        block = hmac.new(
            key_bytes,
            f"aura_ap1_enc:{nonce}:{uname}:{counter}".encode("utf-8"),
            hashlib.sha256,
        ).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def _is_shadow_credentials(password_hash: Any, salt: Any) -> bool:
    p_hash = str(password_hash or "").strip()
    p_salt = str(salt or "").strip()
    return (not p_hash) or (not p_salt) or p_hash == "SHADOW_SESSION_ONLY" or p_salt == "SHADOW"


def _issue_account_proof(username: str, password_hash: str, salt: str) -> str:
    """
    Issues a server-signed, stream-encrypted credential proof (`aura_ap1.<nonce>.<cipher>.<sig>`)
    so ephemeral serverless containers can still verify the user's exact scrypt password across
    cold starts WITHOUT ever exposing raw `password_hash` or `salt` in client storage or `user_vault`.
    Never issues a proof for ephemeral shadow rows (`SHADOW_SESSION_ONLY`).
    """
    uname = str(username or "").strip().lower()
    if not uname or _is_shadow_credentials(password_hash, salt):
        return ""
    nonce = secrets.token_hex(12)
    payload_bytes = json.dumps(
        {
            "v": 1,
            "u": uname,
            "h": str(password_hash),
            "s": str(salt),
            "ts": round(time.time(), 3),
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    secret_seed = _get_or_create_secret("AURA_VAULT_SECRET", "vault_secret")
    keystream = _derive_account_proof_keystream(secret_seed, nonce, uname, len(payload_bytes))
    cipher_bytes = bytes(b ^ k for b, k in zip(payload_bytes, keystream))
    cipher_b64 = base64.urlsafe_b64encode(cipher_bytes).decode("ascii").rstrip("=")
    body = f"aura_ap1.{nonce}.{cipher_b64}"
    sig = hmac.new(secret_seed.encode("utf-8"), body.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def _decrypt_account_proof_raw(account_proof: Any, username: str) -> Optional[Tuple[str, str]]:
    """Verifies HMAC signature of an `aura_ap1` proof and returns raw `(password_hash, salt)`."""
    if not account_proof or not isinstance(account_proof, str):
        return None
    parts = account_proof.strip().split(".")
    if len(parts) != 4 or parts[0] != "aura_ap1":
        return None
    _, nonce, cipher_b64, sig = parts
    if not nonce or not cipher_b64 or not sig:
        return None
    uname = str(username or "").strip().lower().lstrip("@")
    candidate_seeds = [_get_or_create_secret("AURA_VAULT_SECRET", "vault_secret")] + _get_legacy_vault_secret_candidates()
    body = f"aura_ap1.{nonce}.{cipher_b64}"
    matched_seed = None
    for seed in candidate_seeds:
        expected_sig = hmac.new(seed.encode("utf-8"), body.encode("utf-8"), hashlib.sha256).hexdigest()
        if hmac.compare_digest(expected_sig, sig):
            matched_seed = seed
            break
    if not matched_seed:
        return None
    try:
        padded = cipher_b64 + "=" * (-len(cipher_b64) % 4)
        cipher_bytes = base64.urlsafe_b64decode(padded.encode("ascii"))
        keystream = _derive_account_proof_keystream(matched_seed, nonce, uname, len(cipher_bytes))
        plain_bytes = bytes(b ^ k for b, k in zip(cipher_bytes, keystream))
        data = json.loads(plain_bytes.decode("utf-8"))
        if int(data.get("v", 0)) != 1 or str(data.get("u", "")).strip().lower() != uname:
            return None
        p_hash = str(data.get("h", "")).strip()
        p_salt = str(data.get("s", "")).strip()
        if not p_hash or not p_salt:
            return None
        return p_hash, p_salt
    except Exception:
        return None


def _verify_and_extract_account_proof(account_proof: Any, username: str) -> Optional[Tuple[str, str]]:
    """Verifies an `aura_ap1` proof and decrypts real non-shadow `(password_hash, salt)` in memory only."""
    raw = _decrypt_account_proof_raw(account_proof, username)
    if not raw:
        return None
    p_hash, p_salt = raw
    if _is_shadow_credentials(p_hash, p_salt):
        return None
    return p_hash, p_salt


def _is_legacy_shadow_proof(account_proof: Any, username: str) -> bool:
    """Returns True only if proof has a valid server HMAC signature but holds legacy SHADOW credentials."""
    raw = _decrypt_account_proof_raw(account_proof, username)
    return bool(raw and _is_shadow_credentials(raw[0], raw[1]))


def heal_shadow_user_credentials(user_id: int, username: str, account_proof: Any) -> bool:
    """Upgrades an ephemeral shadow user row in-place using a verified real `account_proof`."""
    creds = _verify_and_extract_account_proof(account_proof, username)
    if not creds:
        return False
    real_hash, real_salt = creds
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT password_hash, salt FROM users WHERE id = ?", (int(user_id),))
        row = c.fetchone()
        if not row or not _is_shadow_credentials(row["password_hash"], row["salt"]):
            return False
        c.execute(
            "UPDATE users SET password_hash = ?, salt = ? WHERE id = ?",
            (real_hash, real_salt, int(user_id)),
        )
        conn.commit()
        return c.rowcount > 0
    finally:
        conn.close()


def get_account_proof_for_user(user_id: int) -> str:
    """Returns a fresh signed credential proof for an authenticated user ID (empty for shadow rows)."""
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT username, password_hash, salt FROM users WHERE id = ?", (user_id,))
        row = c.fetchone()
        if not row or _is_shadow_credentials(row["password_hash"], row["salt"]):
            return ""
        return _issue_account_proof(row["username"], row["password_hash"], row["salt"])
    finally:
        conn.close()


def register_user(username: str, password: str, device_label: str = "") -> Dict[str, Any]:
    if not isinstance(username, str) or not isinstance(password, str):
        return {"success": False, "error": "Username and password must be strings."}
    username = username.strip().lower().lstrip("@")
    if len(username) < 3 or len(username) > 64:
        return {"success": False, "error": "Username must be between 3 and 64 characters."}
    if not all(ch.isalnum() or ch in ("_", ".", "-") for ch in username):
        return {"success": False, "error": "Username may only contain letters, numbers, underscores, dots, or hyphens."}
    valid_pass, pass_err = validate_password_strength(password)
    if not valid_pass:
        return {"success": False, "error": pass_err}

    hashed, salt = hash_password(password)
    display_name = username.capitalize()
    now_ts = time.time()
    clean_dev = str(device_label or "").strip()[:80]

    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("""
            INSERT INTO users (username, password_hash, salt, display_name, settings_json, role, last_login_at, last_seen_at, login_count, last_device)
            VALUES (?, ?, ?, ?, ?, 'user', ?, ?, 1, ?)
        """, (username, hashed, salt, display_name, json.dumps({}), now_ts, now_ts, clean_dev))
        user_id = c.lastrowid

        token, expires_at = _issue_signed_session_token(int(user_id), username, display_name, "user")
        c.execute("INSERT INTO auth_sessions (token, user_id, expires_at) VALUES (?, ?, ?)", (token, user_id, expires_at))

        default_thread_id = f"th_{secrets.token_hex(8)}"
        c.execute("""
            INSERT INTO threads (id, user_id, title, is_pinned)
            VALUES (?, ?, ?, 1)
        """, (default_thread_id, user_id, "Welcome & Overview"))

        conn.commit()
        return {
            "success": True,
            "token": token,
            "account_proof": _issue_account_proof(username, hashed, salt),
            "user": {
                "id": user_id,
                "username": username,
                "display_name": display_name,
                "role": "user"
            },
            "default_thread_id": default_thread_id
        }
    except sqlite3.IntegrityError:
        return {"success": False, "error": "This username is already taken. Please choose another."}
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        conn.close()


def login_or_register_oauth_user(
    email: str,
    display_name: str,
    provider_uid: str,
    vault_backup: Optional[Dict[str, Any]] = None,
    device_label: str = "",
) -> Dict[str, Any]:
    """Authenticate or provision an isolated AURA user from a verified Firebase Google token."""
    clean_email = str(email or "").strip().lower()
    clean_uid = str(provider_uid or "").strip()
    if not clean_email or "@" not in clean_email or not clean_uid:
        return {"success": False, "error": "Verified Google account email and UID are required."}

    uid_digest = hashlib.sha256(clean_uid.encode("utf-8")).hexdigest()[:12]
    default_username = f"google_{uid_digest}"
    pretty_name = str(display_name or "").strip()[:64] or clean_email.split("@", 1)[0].capitalize()
    now_ts = time.time()
    clean_dev = str(device_label or "").strip()[:80]

    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute(
            "SELECT id, username, password_hash, salt, display_name, settings_json, COALESCE(role, 'user') as role, COALESCE(is_banned, 0) as is_banned, COALESCE(ban_reason, '') as ban_reason FROM users WHERE username = ?",
            (default_username,),
        )
        row = c.fetchone()
        if not row:
            c.execute(
                "SELECT id, username, password_hash, salt, display_name, settings_json, COALESCE(role, 'user') as role, COALESCE(is_banned, 0) as is_banned, COALESCE(ban_reason, '') as ban_reason FROM users WHERE settings_json LIKE ?",
                (f"%{clean_uid}%",),
            )
            for cand in c.fetchall():
                try:
                    cand_st = json.loads(cand["settings_json"] or "{}")
                except Exception:
                    cand_st = {}
                if isinstance(cand_st, dict) and str(cand_st.get("oauth_uid") or "") == clean_uid:
                    row = cand
                    break

        is_new_user = False
        needs_username_setup = False

        if row:
            if int(row["is_banned"] or 0) == 1:
                reason = str(row["ban_reason"] or "").strip()
                detail = f" Reason: {reason}." if reason else ""
                return {
                    "success": False,
                    "banned": True,
                    "error": f"This AURA account has been suspended by the administrator.{detail}",
                }
            user_id = int(row["id"])
            username = str(row["username"])
            role = str(row["role"] or "user")
            hashed = str(row["password_hash"])
            salt = str(row["salt"])
            try:
                existing_st = json.loads(row["settings_json"] or "{}")
            except Exception:
                existing_st = {}
            if not isinstance(existing_st, dict):
                existing_st = {}
            prof_st = existing_st.get("profile") if isinstance(existing_st.get("profile"), dict) else {}
            if prof_st.get("display_name"):
                pretty_name = str(prof_st["display_name"]).strip()[:64] or pretty_name
            elif row["display_name"]:
                pretty_name = str(row["display_name"]).strip()[:64] or pretty_name
            needs_username_setup = bool(
                existing_st.get("needs_username_setup")
                or (username.startswith("google_") and not existing_st.get("custom_username_set"))
            )
            c.execute(
                "UPDATE users SET display_name = ?, last_login_at = ?, last_seen_at = ?, login_count = COALESCE(login_count, 0) + 1, last_device = ? WHERE id = ?",
                (pretty_name, now_ts, now_ts, clean_dev, user_id),
            )
        else:
            is_new_user = True
            needs_username_setup = True
            username = default_username
            random_pw = secrets.token_urlsafe(32)
            hashed, salt = hash_password(random_pw)
            settings_obj = {
                "oauth_provider": "firebase_google",
                "oauth_uid": clean_uid,
                "email": clean_email,
                "needs_username_setup": True,
                "trial_started_at": now_ts,
                "profile": {
                    "display_name": pretty_name[:48],
                    "email": clean_email[:120],
                    "email_updates_opt_in": True,
                    "theme": "obsidian",
                    "onboarding_completed": False,
                },
            }
            c.execute(
                """
                INSERT INTO users (username, password_hash, salt, display_name, settings_json, role, last_login_at, last_seen_at, login_count, last_device)
                VALUES (?, ?, ?, ?, ?, 'user', ?, ?, 1, ?)
                """,
                (username, hashed, salt, pretty_name, json.dumps(settings_obj), now_ts, now_ts, clean_dev),
            )
            user_id = int(c.lastrowid)
            role = "user"
            default_thread_id = f"th_{secrets.token_hex(8)}"
            c.execute(
                "INSERT INTO threads (id, user_id, title, is_pinned) VALUES (?, ?, ?, 1)",
                (default_thread_id, user_id, "Welcome & Overview"),
            )

        token, expires_at = _issue_signed_session_token(user_id, username, pretty_name, role)
        c.execute("INSERT INTO auth_sessions (token, user_id, expires_at) VALUES (?, ?, ?)", (token, user_id, expires_at))
        conn.commit()

        vault_restored = False
        if vault_backup and isinstance(vault_backup, dict):
            try:
                vault_restored = bool(restore_user_vault(vault_backup, authenticated_user_id=user_id))
            except Exception:
                vault_restored = False

        return {
            "success": True,
            "token": token,
            "account_proof": _issue_account_proof(username, hashed, salt),
            "is_new_user": is_new_user,
            "needs_username_setup": needs_username_setup,
            "vault_restored": vault_restored,
            "user": {
                "id": user_id,
                "username": username,
                "display_name": pretty_name,
                "email": clean_email,
                "role": role,
                "auth_provider": "google",
                "needs_username_setup": needs_username_setup,
            },
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        conn.close()


def set_user_username(user_id: int, new_username: str) -> Dict[str, Any]:
    """Sets or updates an authenticated user's unique @username handle and rotates their session token."""
    if not isinstance(new_username, str):
        return {"success": False, "status": 400, "error": "Username must be a string."}
    clean_u = new_username.strip().lower().lstrip("@")
    if len(clean_u) < 3 or len(clean_u) > 32:
        return {"success": False, "status": 400, "error": "Username must be between 3 and 32 characters."}
    if not all(ch.isalnum() or ch in ("_", ".", "-") for ch in clean_u):
        return {"success": False, "status": 400, "error": "Username may only contain letters, numbers, underscores, dots, or hyphens."}
    if clean_u.startswith(("google_", "guest_")):
        return {"success": False, "status": 400, "error": "Please choose a personal @username handle (not starting with google_ or guest_)."}
    if clean_u in ("admin", "root", "system", "support"):
        return {"success": False, "status": 409, "error": "This @username is reserved. Please choose another."}

    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute(
            "SELECT id, username, password_hash, salt, display_name, settings_json, COALESCE(role, 'user') as role FROM users WHERE id = ?",
            (int(user_id),),
        )
        row = c.fetchone()
        if not row:
            return {"success": False, "status": 404, "error": "Account not found."}

        c.execute("SELECT id FROM users WHERE LOWER(username) = ? AND id != ?", (clean_u, int(user_id)))
        if c.fetchone():
            return {"success": False, "status": 409, "error": "This @username is already taken. Please choose another."}

        try:
            settings_obj = json.loads(row["settings_json"] or "{}")
        except Exception:
            settings_obj = {}
        if not isinstance(settings_obj, dict):
            settings_obj = {}
        settings_obj["needs_username_setup"] = False
        settings_obj["custom_username_set"] = True

        display_name = str(row["display_name"] or clean_u).strip()[:64] or clean_u
        role = str(row["role"] or "user")
        hashed = str(row["password_hash"])
        salt = str(row["salt"])

        c.execute(
            "UPDATE users SET username = ?, settings_json = ? WHERE id = ?",
            (clean_u, json.dumps(settings_obj), int(user_id)),
        )
        token, expires_at = _issue_signed_session_token(int(user_id), clean_u, display_name, role)
        c.execute("INSERT INTO auth_sessions (token, user_id, expires_at) VALUES (?, ?, ?)", (token, int(user_id), expires_at))
        conn.commit()
        return {
            "success": True,
            "username": clean_u,
            "token": token,
            "account_proof": _issue_account_proof(clean_u, hashed, salt),
            "needs_username_setup": False,
            "user": {
                "id": int(user_id),
                "username": clean_u,
                "display_name": display_name,
                "email": str(settings_obj.get("email") or ""),
                "role": role,
                "needs_username_setup": False,
            },
        }
    except sqlite3.IntegrityError:
        return {"success": False, "status": 409, "error": "This @username is already taken. Please choose another."}
    except Exception as e:
        return {"success": False, "status": 500, "error": str(e)}
    finally:
        conn.close()


def login_user(
    username: str,
    password: str,
    vault_backup: Optional[Dict[str, Any]] = None,
    account_proof: Optional[str] = None,
    backup_proofs: Optional[List[str]] = None,
    device_label: str = "",
) -> Dict[str, Any]:
    if not isinstance(username, str) or not isinstance(password, str):
        return {"success": False, "error": "Invalid username or password."}
    username = username.strip().lower().lstrip("@")
    clean_dev = str(device_label or "").strip()[:80]
    allowed, wait_sec = check_login_rate_limit(username)
    if not allowed:
        return {"success": False, "error": f"Too many failed login attempts. Please wait {wait_sec} seconds before trying again."}

    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "SELECT id, username, password_hash, salt, display_name, settings_json, COALESCE(role, 'user') as role, COALESCE(is_banned, 0) as is_banned, COALESCE(ban_reason, '') as ban_reason FROM users WHERE username = ?",
        (username,)
    )
    row = c.fetchone()
    if not row and "@" in username:
        # Email + Password login: resolve user whose profile.email matches (case-insensitive)
        c.execute(
            "SELECT id, username, password_hash, salt, display_name, settings_json, COALESCE(role, 'user') as role, COALESCE(is_banned, 0) as is_banned, COALESCE(ban_reason, '') as ban_reason FROM users WHERE LOWER(COALESCE(settings_json, '')) LIKE ?",
            (f"%{username}%",),
        )
        for cand in c.fetchall() or []:
            try:
                st_c = json.loads(cand["settings_json"] or "{}")
                prof_c = st_c.get("profile") if isinstance(st_c, dict) else {}
                em_c = str((prof_c or {}).get("email") or "").strip().lower()
                if em_c == username:
                    row = cand
                    username = str(cand["username"] or username).strip().lower()
                    break
            except Exception:
                continue
    if row and int(row["is_banned"] or 0) == 1:
        reason = str(row["ban_reason"] or "").strip()
        conn.close()
        detail = f" Reason: {reason}." if reason else ""
        return {
            "success": False,
            "banned": True,
            "error": f"This AURA account has been suspended by the administrator.{detail} Use Chat with Admin inside AURA for assistance.",
        }
    row_is_shadow = bool(row and _is_shadow_credentials(row["password_hash"], row["salt"]))

    if not row or row_is_shadow:
        # Resilient multi-instance / serverless cold-start & shadow-row account restoration:
        # 1) Strict path: verify exact scrypt password via server-signed encrypted `account_proof`
        #    (or persistent HttpOnly `backup_proofs` cookie).
        candidate_proofs: List[str] = []
        primary_is_legacy_shadow = False
        if account_proof and isinstance(account_proof, str) and account_proof.strip():
            if _is_legacy_shadow_proof(account_proof, username):
                primary_is_legacy_shadow = True
            else:
                candidate_proofs.append(account_proof.strip())
        if backup_proofs and isinstance(backup_proofs, (list, tuple)):
            for bp in backup_proofs:
                if isinstance(bp, str) and bp.strip() and bp.strip() not in candidate_proofs:
                    if not _is_legacy_shadow_proof(bp, username):
                        candidate_proofs.append(bp.strip())

        proof_creds: Optional[Tuple[str, str]] = None
        for cand in candidate_proofs:
            extracted = _verify_and_extract_account_proof(cand, username)
            if extracted:
                proof_creds = extracted
                break

        # If caller explicitly provided a non-shadow account_proof and it failed HMAC/username checks
        # (and no valid backup proof succeeded), fail closed immediately (prevents tampered proof fallback).
        if account_proof and not primary_is_legacy_shadow and not proof_creds:
            conn.close()
            record_login_failure(username)
            return {"success": False, "error": "Invalid username or password."}

        if proof_creds:
            stored_hash, stored_salt = proof_creds
            ok, needs_upgrade = verify_password(password, stored_hash, stored_salt)
            if not ok:
                conn.close()
                record_login_failure(username)
                return {"success": False, "error": "Invalid username or password."}
            eff_hash, eff_salt = hash_password(password) if needs_upgrade else (stored_hash, stored_salt)
            now_ts = time.time()
            try:
                if row_is_shadow and row:
                    target_uid = int(row["id"])
                    user_role = row["role"] if "role" in row.keys() else "user"
                    disp_name = row["display_name"] or username.capitalize()
                    c.execute(
                        "UPDATE users SET password_hash = ?, salt = ?, last_login_at = ?, last_seen_at = ?, login_count = COALESCE(login_count, 0) + 1, last_device = CASE WHEN ? != '' THEN ? ELSE last_device END WHERE id = ?",
                        (eff_hash, eff_salt, now_ts, now_ts, clean_dev, clean_dev, target_uid),
                    )
                else:
                    disp_name = username.capitalize()
                    user_role = "user"
                    c.execute(
                        """
                        INSERT INTO users (username, password_hash, salt, display_name, settings_json, role, last_login_at, last_seen_at, login_count, last_device)
                        VALUES (?, ?, ?, ?, ?, 'user', ?, ?, 1, ?)
                        """,
                        (username, eff_hash, eff_salt, disp_name, json.dumps({}), now_ts, now_ts, clean_dev),
                    )
                    target_uid = int(c.lastrowid)
                    has_vault_threads = (
                        isinstance(vault_backup, dict)
                        and isinstance((vault_backup.get("payload") or {}).get("threads"), list)
                        and len((vault_backup.get("payload") or {}).get("threads") or []) > 0
                    )
                    if not has_vault_threads:
                        c.execute(
                            "INSERT INTO threads (id, user_id, title, is_pinned) VALUES (?, ?, ?, 1)",
                            (f"th_{secrets.token_hex(8)}", target_uid, "Welcome & Overview"),
                        )
                token, expires_at = _issue_signed_session_token(target_uid, username, disp_name, user_role)
                c.execute("INSERT INTO auth_sessions (token, user_id, expires_at) VALUES (?, ?, ?)", (token, target_uid, expires_at))
                conn.commit()
            finally:
                conn.close()
            restored_ok = False
            if vault_backup and isinstance(vault_backup, dict):
                restored_ok = restore_user_vault(vault_backup, authenticated_user_id=target_uid)
            clear_login_failures(username)
            return {
                "success": True,
                "token": token,
                "account_proof": _issue_account_proof(username, eff_hash, eff_salt),
                "user": {
                    "id": target_uid,
                    "username": username,
                    "display_name": disp_name,
                    "role": user_role,
                },
                "vault_restored": restored_ok or bool(vault_backup),
                "session_restored": True,
            }

        # 2) Legacy compatibility path (signed vault_backup without separate non-shadow proof token):
        #    NEVER accepts forged/unsigned vaults; verifies vault HMAC signature first.
        if vault_backup and isinstance(vault_backup, dict):
            vault_username = str(vault_backup.get("username", "")).strip().lower()
            v_payload = vault_backup.get("payload")
            v_sig = str(vault_backup.get("signature", ""))
            sig_ok = False
            if vault_username == username and isinstance(v_payload, dict) and v_sig:
                try:
                    canonical = json.dumps(v_payload, sort_keys=True, separators=(",", ":"))
                    sig_ok = hmac.compare_digest(compute_vault_signature(canonical), v_sig)
                except Exception:
                    sig_ok = False
            if sig_ok:
                valid_pw, pw_err = validate_password_strength(password)
                if not valid_pw:
                    conn.close()
                    record_login_failure(username)
                    return {"success": False, "error": pw_err or "Invalid username or password."}
                if row_is_shadow and row:
                    target_uid = int(row["id"])
                    user_role = row["role"] if "role" in row.keys() else "user"
                    disp_name = row["display_name"] or username.capitalize()
                    new_hash, new_salt = hash_password(password)
                    c.execute(
                        "UPDATE users SET password_hash = ?, salt = ? WHERE id = ?",
                        (new_hash, new_salt, target_uid),
                    )
                    token, expires_at = _issue_signed_session_token(target_uid, username, disp_name, user_role)
                    c.execute("INSERT INTO auth_sessions (token, user_id, expires_at) VALUES (?, ?, ?)", (token, target_uid, expires_at))
                    conn.commit()
                    conn.close()
                    restore_user_vault(vault_backup, authenticated_user_id=target_uid)
                    clear_login_failures(username)
                    return {
                        "success": True,
                        "token": token,
                        "account_proof": _issue_account_proof(username, new_hash, new_salt),
                        "user": {
                            "id": target_uid,
                            "username": username,
                            "display_name": disp_name,
                            "role": user_role,
                        },
                        "vault_restored": True,
                    }
                conn.close()
                reg_res = register_user(username, password)
                if reg_res.get("success"):
                    new_uid = reg_res["user"]["id"]
                    restore_user_vault(vault_backup, authenticated_user_id=new_uid)
                    clear_login_failures(username)
                    return {
                        "success": True,
                        "token": reg_res["token"],
                        "account_proof": reg_res.get("account_proof", ""),
                        "user": reg_res["user"],
                        "vault_restored": True,
                    }
                return {"success": False, "error": reg_res.get("error", "Invalid username or password.")}

        # 3) Cold-Start Owner Lifetime Access (Zero Plaintext: strictly salted SHA-256 digest check).
        #    Ensures @ig.ahmed.irl never loses login access across Vercel serverless cold starts or new devices.
        owner_uname = os.environ.get("AURA_KEY_ADMIN_USERNAME", "ig.ahmed.irl").strip().lower() or "ig.ahmed.irl"
        if not row and username == owner_uname and not account_proof:
            try:
                import aura_membership as _am
                if _am._verify_admin_vault_password(password):
                    conn.close()
                    reg_owner = register_user(username, password, device_label=clean_dev)
                    if reg_owner.get("success"):
                        clear_login_failures(username)
                        reg_owner["owner_cold_start_restored"] = True
                        return reg_owner
            except Exception:
                pass
        conn.close()
        record_login_failure(username)
        return {"success": False, "error": "Invalid username or password."}

    user_id = row["id"]
    is_valid, needs_upgrade = verify_password(password, row["password_hash"], row["salt"])
    if not is_valid:
        conn.close()
        record_login_failure(username)
        return {"success": False, "error": "Invalid username or password."}

    eff_hash = row["password_hash"]
    eff_salt = row["salt"]
    if needs_upgrade:
        new_hash, new_salt = hash_password(password)
        c.execute("UPDATE users SET password_hash = ?, salt = ? WHERE id = ?", (new_hash, new_salt, user_id))
        conn.commit()
        eff_hash, eff_salt = new_hash, new_salt

    clear_login_failures(username)
    now_ts = time.time()
    if clean_dev:
        c.execute(
            "UPDATE users SET last_login_at = ?, last_seen_at = ?, login_count = COALESCE(login_count, 0) + 1, last_device = ? WHERE id = ?",
            (now_ts, now_ts, clean_dev, user_id),
        )
    else:
        c.execute(
            "UPDATE users SET last_login_at = ?, last_seen_at = ?, login_count = COALESCE(login_count, 0) + 1 WHERE id = ?",
            (now_ts, now_ts, user_id),
        )
    user_role = row["role"] if "role" in row.keys() else "user"
    disp_name = row["display_name"] or row["username"].capitalize()
    token, expires_at = _issue_signed_session_token(int(user_id), row["username"], disp_name, user_role)
    c.execute("INSERT INTO auth_sessions (token, user_id, expires_at) VALUES (?, ?, ?)", (token, user_id, expires_at))
    conn.commit()
    conn.close()

    return {
        "success": True,
        "token": token,
        "account_proof": _issue_account_proof(row["username"], eff_hash, eff_salt),
        "user": {
            "id": user_id,
            "username": row["username"],
            "display_name": disp_name,
            "role": user_role
        }
    }


def change_user_password(
    user_id: int,
    current_password: str,
    new_password: str,
    account_proof: Optional[str] = None,
) -> Dict[str, Any]:
    """Rotates a user's password after verifying current_password and revokes all prior sessions."""
    valid_pass, pass_err = validate_password_strength(new_password)
    if not valid_pass:
        return {"success": False, "error": pass_err}
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT username, display_name, COALESCE(role, 'user') as role, password_hash, salt FROM users WHERE id = ?", (user_id,))
        row = c.fetchone()
        if not row:
            return {"success": False, "error": "Account not found."}
        stored_hash, stored_salt = row["password_hash"], row["salt"]
        if _is_shadow_credentials(stored_hash, stored_salt) and account_proof:
            proof_creds = _verify_and_extract_account_proof(account_proof, row["username"])
            if proof_creds:
                stored_hash, stored_salt = proof_creds
        ok, _ = verify_password(current_password, stored_hash, stored_salt)
        if not ok:
            return {"success": False, "error": "Current password is incorrect."}
        new_hash, new_salt = hash_password(new_password)
        c.execute("UPDATE users SET password_hash = ?, salt = ? WHERE id = ?", (new_hash, new_salt, user_id))
        c.execute("DELETE FROM auth_sessions WHERE user_id = ?", (user_id,))
        c.execute(
            "INSERT OR REPLACE INTO user_revocations (username, revoked_before) VALUES (?, ?)",
            (str(row["username"]).lower(), time.time() - 0.002),
        )
        fresh_token, expires_at = _issue_signed_session_token(
            int(user_id),
            row["username"],
            row["display_name"] or row["username"].capitalize(),
            row["role"] if "role" in row.keys() else "user",
        )
        c.execute("INSERT INTO auth_sessions (token, user_id, expires_at) VALUES (?, ?, ?)", (fresh_token, user_id, expires_at))
        conn.commit()
        return {
            "success": True,
            "token": fresh_token,
            "account_proof": _issue_account_proof(row["username"], new_hash, new_salt),
            "message": "Password updated and old sessions revoked.",
        }
    finally:
        conn.close()


def delete_user_account(user_id: int, password: str, account_proof: Optional[str] = None) -> Dict[str, Any]:
    """Deletes a user's account and cascades removal of all sessions, threads, messages, memories, and projects."""
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT username, password_hash, salt FROM users WHERE id = ?", (user_id,))
        row = c.fetchone()
        if not row:
            return {"success": False, "error": "Account not found."}
        stored_hash, stored_salt = row["password_hash"], row["salt"]
        if _is_shadow_credentials(stored_hash, stored_salt) and account_proof:
            proof_creds = _verify_and_extract_account_proof(account_proof, row["username"])
            if proof_creds:
                stored_hash, stored_salt = proof_creds
        ok, _ = verify_password(password, stored_hash, stored_salt)
        if not ok:
            return {"success": False, "error": "Incorrect password."}
        c.execute(
            "INSERT OR REPLACE INTO user_revocations (username, revoked_before) VALUES (?, ?)",
            (str(row["username"]).lower(), time.time() + 1.0),
        )
        c.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        return {"success": True, "message": "Account and all associated data permanently deleted."}
    finally:
        conn.close()


def bootstrap_admin_user(user_id: int, provided_secret: str) -> Dict[str, Any]:
    """
    Promotes an authenticated user to 'admin' ONLY when AURA_ADMIN_BOOTSTRAP_TOKEN
    is configured on the server and matches provided_secret in constant time.
    """
    configured = os.environ.get("AURA_ADMIN_BOOTSTRAP_TOKEN", "").strip()
    if not configured or len(configured) < 16:
        return {"success": False, "error": "Admin bootstrap is disabled (configure AURA_ADMIN_BOOTSTRAP_TOKEN >= 16 chars on server)."}
    if not provided_secret or not hmac.compare_digest(configured, provided_secret.strip()):
        return {"success": False, "error": "Invalid admin bootstrap token."}
    set_user_role(user_id, "admin")
    return {"success": True, "role": "admin"}


def create_session_token(user_id: int) -> str:
    """Generates and registers a signed active session token for a given user ID."""
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT username, display_name, COALESCE(role, 'user') as role FROM users WHERE id = ?", (user_id,))
    u_row = c.fetchone()
    if u_row:
        token, expires_at = _issue_signed_session_token(
            int(user_id),
            u_row["username"],
            u_row["display_name"] or u_row["username"].capitalize(),
            u_row["role"] if "role" in u_row.keys() else "user",
        )
    else:
        token = secrets.token_hex(24)
        expires_at = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=30)).isoformat()
    c.execute("INSERT INTO auth_sessions (token, user_id, expires_at) VALUES (?, ?, ?)", (token, user_id, expires_at))
    conn.commit()
    conn.close()
    return token


def authenticate_token(token: str, touch_device: str = "") -> Optional[Dict[str, Any]]:
    if not token or not isinstance(token, str):
        return None
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    now_ts = time.time()
    clean_dev = str(touch_device or "").strip()[:80]
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT 1 FROM revoked_sessions WHERE token_hash = ?", (token_hash,))
        if c.fetchone():
            return None

        c.execute("""
            SELECT u.id, u.username, u.display_name, u.settings_json, s.expires_at,
                   COALESCE(u.role, 'user') as role,
                   COALESCE(u.is_banned, 0) as is_banned,
                   u.last_seen_at,
                   COALESCE(u.last_device, '') as last_device
            FROM auth_sessions s
            JOIN users u ON s.user_id = u.id
            WHERE s.token = ?
        """, (token,))
        row = c.fetchone()

        signed_payload = _verify_signed_session_token(token) if token.startswith("aura_s2.") else None
        if signed_payload:
            uname = str(signed_payload.get("u", "")).lower()
            c.execute("SELECT revoked_before FROM user_revocations WHERE username = ?", (uname,))
            rev_row = c.fetchone()
            if rev_row and float(signed_payload.get("iat", 0)) < float(rev_row["revoked_before"]):
                c.execute("DELETE FROM auth_sessions WHERE token = ?", (token,))
                conn.commit()
                return None

        if not row:
            # Stateless cold-start / multi-container rehydration for valid signed aura_s2 tokens
            if not signed_payload:
                return None
            uname = str(signed_payload["u"]).strip().lower()
            disp = str(signed_payload.get("dn") or uname.capitalize())
            role = str(signed_payload.get("r") or "user")
            c.execute(
                "SELECT id, username, display_name, settings_json, COALESCE(role, 'user') as role, COALESCE(is_banned, 0) as is_banned FROM users WHERE username = ?",
                (uname,),
            )
            u_row = c.fetchone()
            if u_row and int(u_row["is_banned"] or 0) == 1:
                return None
            if not u_row:
                c.execute("""
                    INSERT OR IGNORE INTO users (username, password_hash, salt, display_name, settings_json, role, last_login_at, last_seen_at, login_count, last_device)
                    VALUES (?, 'SHADOW_SESSION_ONLY', 'SHADOW', ?, ?, ?, ?, ?, 1, ?)
                """, (uname, disp, json.dumps({}), role, now_ts, now_ts, clean_dev))
                c.execute(
                    "SELECT id, username, display_name, settings_json, COALESCE(role, 'user') as role, COALESCE(is_banned, 0) as is_banned FROM users WHERE username = ?",
                    (uname,),
                )
                u_row = c.fetchone()
                if not u_row or int(u_row["is_banned"] or 0) == 1:
                    return None
            actual_uid = int(u_row["id"])
            exp_iso = datetime.datetime.fromtimestamp(float(signed_payload["exp"]), tz=datetime.timezone.utc).isoformat()
            c.execute(
                "INSERT OR IGNORE INTO auth_sessions (token, user_id, expires_at) VALUES (?, ?, ?)",
                (token, actual_uid, exp_iso),
            )
            if clean_dev:
                c.execute("UPDATE users SET last_seen_at = ?, last_device = ? WHERE id = ?", (now_ts, clean_dev, actual_uid))
            else:
                c.execute("UPDATE users SET last_seen_at = ? WHERE id = ?", (now_ts, actual_uid))
            conn.commit()
            try:
                parsed_settings = json.loads(u_row["settings_json"] or "{}")
            except Exception:
                parsed_settings = {}
            return {
                "id": actual_uid,
                "username": u_row["username"],
                "display_name": u_row["display_name"] or u_row["username"].capitalize(),
                "role": u_row["role"] if "role" in u_row.keys() else "user",
                "settings": parsed_settings,
            }

        # Enforce immediate admin ban kill-switch on live sessions
        if int(row["is_banned"] or 0) == 1:
            c.execute("DELETE FROM auth_sessions WHERE token = ?", (token,))
            conn.commit()
            return None

        # Fail-closed session expiration validation
        expires_at_str = row["expires_at"]
        if not expires_at_str:
            c.execute("DELETE FROM auth_sessions WHERE token = ?", (token,))
            conn.commit()
            return None
        try:
            exp = datetime.datetime.fromisoformat(str(expires_at_str))
            now = datetime.datetime.now(datetime.timezone.utc)
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=datetime.timezone.utc)
            if exp < now:
                c.execute("DELETE FROM auth_sessions WHERE token = ?", (token,))
                conn.commit()
                return None
        except (ValueError, TypeError):
            c.execute("DELETE FROM auth_sessions WHERE token = ?", (token,))
            conn.commit()
            return None

        # Throttled real-time activity heartbeat for Admin Users Directory
        prev_seen = float(row["last_seen_at"] or 0)
        prev_dev = str(row["last_device"] or "")
        if (now_ts - prev_seen) >= 45.0 or (clean_dev and clean_dev != prev_dev):
            try:
                if clean_dev:
                    c.execute("UPDATE users SET last_seen_at = ?, last_device = ? WHERE id = ?", (now_ts, clean_dev, int(row["id"])))
                else:
                    c.execute("UPDATE users SET last_seen_at = ? WHERE id = ?", (now_ts, int(row["id"])))
                conn.commit()
            except Exception:
                pass

        try:
            parsed_settings = json.loads(row["settings_json"] or "{}")
        except Exception:
            parsed_settings = {}
        return {
            "id": row["id"],
            "username": row["username"],
            "display_name": row["display_name"] or row["username"].capitalize(),
            "role": row["role"] if "role" in row.keys() else "user",
            "settings": parsed_settings,
        }
    finally:
        conn.close()


def revoke_session(token: str) -> bool:
    if not token or not isinstance(token, str):
        return False
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM auth_sessions WHERE token = ?", (token,))
    affected = c.rowcount > 0
    c.execute("INSERT OR REPLACE INTO revoked_sessions (token_hash, revoked_at) VALUES (?, ?)", (token_hash, time.time()))
    conn.commit()
    conn.close()
    return affected or token.startswith("aura_s2.")


# ===================================================================================
# THREADS & MESSAGES API
# ===================================================================================

def get_user_threads(user_id: int) -> List[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        SELECT id, title, is_pinned, updated_at
        FROM threads
        WHERE user_id = ?
        ORDER BY is_pinned DESC, updated_at DESC
    """, (user_id,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def create_user_thread(user_id: int, title: str = "New Session", thread_id: Optional[str] = None) -> Dict[str, Any]:
    if not thread_id or not isinstance(thread_id, str):
        thread_id = f"th_{secrets.token_hex(8)}"
    else:
        # Sanitize client-supplied thread_id to safe alphanumeric/underscore/hyphen characters
        safe_chars = "".join(ch for ch in thread_id if ch.isalnum() or ch in ("_", "-"))[:64]
        thread_id = safe_chars if len(safe_chars) >= 4 else f"th_{secrets.token_hex(8)}"

    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id, title, is_pinned, user_id FROM threads WHERE id = ?", (thread_id,))
    existing = c.fetchone()
    if existing:
        if existing["user_id"] == user_id:
            conn.close()
            return {"id": existing["id"], "title": existing["title"], "is_pinned": existing["is_pinned"]}
        # Never collide with another user's thread ID
        thread_id = f"th_{secrets.token_hex(8)}"

    clean_title = (title or "New Session").strip()[:120] or "New Session"
    c.execute("""
        INSERT INTO threads (id, user_id, title)
        VALUES (?, ?, ?)
    """, (thread_id, user_id, clean_title))
    conn.commit()
    conn.close()
    return {"id": thread_id, "title": clean_title, "is_pinned": 0}


def rename_user_thread(user_id: int, thread_id: str, new_title: str) -> bool:
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        UPDATE threads
        SET title = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ? AND user_id = ?
    """, (new_title.strip()[:120], thread_id, user_id))
    affected = c.rowcount > 0
    conn.commit()
    conn.close()
    return affected


def pin_user_thread(user_id: int, thread_id: str, is_pinned: bool) -> bool:
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        UPDATE threads
        SET is_pinned = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ? AND user_id = ?
    """, (1 if is_pinned else 0, thread_id, user_id))
    affected = c.rowcount > 0
    conn.commit()
    conn.close()
    return affected


def delete_user_thread(user_id: int, thread_id: str) -> bool:
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM threads WHERE id = ? AND user_id = ?", (thread_id, user_id))
    affected = c.rowcount > 0
    conn.commit()
    conn.close()
    return affected


def get_thread_messages(user_id: int, thread_id: str) -> List[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        SELECT id, role, content, tools_json, created_at
        FROM messages
        WHERE thread_id = ? AND user_id = ?
        ORDER BY id ASC
    """, (thread_id, user_id))
    rows = c.fetchall()
    conn.close()
    res = []
    for r in rows:
        d = dict(r)
        d["tools"] = json.loads(d["tools_json"]) if d["tools_json"] else []
        res.append(d)
    return res


def save_message(user_id: int, thread_id: str, role: str, content: str, tools: Optional[List[Dict[str, Any]]] = None):
    safe_tid = "".join(ch for ch in str(thread_id or "") if ch.isalnum() or ch in ("_", "-"))[:64] or f"th_{secrets.token_hex(8)}"
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id, user_id, title FROM threads WHERE id = ?", (safe_tid,))
    t_row = c.fetchone()
    clean_first = content.strip().split("\n")[0].strip()
    auto_title = (clean_first[:42] + "...") if len(clean_first) > 42 else (clean_first or "New Conversation")
    if not t_row:
        c.execute("""
            INSERT INTO threads (id, user_id, title)
            VALUES (?, ?, ?)
        """, (safe_tid, user_id, auto_title))
    elif t_row["user_id"] != user_id:
        # Prevent cross-tenant thread ID collision
        safe_tid = f"th_{user_id}_{secrets.token_hex(6)}"
        c.execute("""
            INSERT INTO threads (id, user_id, title)
            VALUES (?, ?, ?)
        """, (safe_tid, user_id, auto_title))
    elif role == "user" and str(t_row["title"]) in ("New Session", "Welcome & Overview", "New Conversation"):
        c.execute("SELECT COUNT(*) as cnt FROM messages WHERE thread_id = ? AND user_id = ?", (safe_tid, user_id))
        m_cnt_row = c.fetchone()
        m_cnt = (m_cnt_row["cnt"] if isinstance(m_cnt_row, (dict, sqlite3.Row)) else m_cnt_row[0]) if m_cnt_row else 0
        if m_cnt == 0 and auto_title:
            c.execute("UPDATE threads SET title = ? WHERE id = ? AND user_id = ?", (auto_title, safe_tid, user_id))

    tools_str = json.dumps(tools) if tools else None
    c.execute("""
        INSERT INTO messages (thread_id, user_id, role, content, tools_json)
        VALUES (?, ?, ?, ?, ?)
    """, (safe_tid, user_id, role, content, tools_str))
    c.execute("""
        UPDATE threads
        SET updated_at = CURRENT_TIMESTAMP
        WHERE id = ? AND user_id = ?
    """, (safe_tid, user_id))
    conn.commit()
    conn.close()


# ===================================================================================
# PER-USER MEMORY API
# ===================================================================================

def get_user_memories(user_id: int, search: str = "") -> List[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    q = str(search or "").strip()
    if q:
        like_pat = f"%{q}%"
        c.execute("""
            SELECT key, value, created_at
            FROM user_memories
            WHERE user_id = ? AND (LOWER(key) LIKE LOWER(?) OR LOWER(value) LIKE LOWER(?))
            ORDER BY created_at DESC
        """, (int(user_id), like_pat, like_pat))
    else:
        c.execute("""
            SELECT key, value, created_at
            FROM user_memories
            WHERE user_id = ?
            ORDER BY created_at DESC
        """, (int(user_id),))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def save_user_memory(user_id: int, key: str, value: str, category: str = "fact") -> Dict[str, Any]:
    clean_key = str(key or "").strip()[:120]
    clean_val = str(value or "").strip()[:4000]
    clean_cat = str(category or "fact").strip()[:40] or "fact"
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        INSERT INTO user_memories (user_id, key, value)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value, created_at = CURRENT_TIMESTAMP
    """, (int(user_id), clean_key, clean_val))
    conn.commit()
    conn.close()
    return {"success": True, "key": clean_key, "value": clean_val, "category": clean_cat}


def delete_user_memory(user_id: int, key: str) -> bool:
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM user_memories WHERE user_id = ? AND key = ?", (int(user_id), str(key or "").strip()))
    affected = c.rowcount > 0
    conn.commit()
    conn.close()
    return affected


def clear_user_memories(user_id: int) -> int:
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM user_memories WHERE user_id = ?", (int(user_id),))
    deleted = max(0, int(c.rowcount or 0))
    conn.commit()
    conn.close()
    return deleted


def get_user_settings_dict(user_id: int) -> Dict[str, Any]:
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT settings_json FROM users WHERE id = ?", (user_id,))
        row = c.fetchone()
        if not row:
            return {}
        raw = row["settings_json"] if isinstance(row, (dict, sqlite3.Row)) else row[0]
        parsed = json.loads(raw or "{}")
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}
    finally:
        conn.close()


def save_user_settings(user_id: int, settings: Dict[str, Any]) -> bool:
    conn = get_connection()
    c = conn.cursor()
    c.execute("UPDATE users SET settings_json = ? WHERE id = ?", (json.dumps(settings), user_id))
    conn.commit()
    conn.close()
    return True


def record_chat_quota_event(user_id: int, created_at: Optional[float] = None) -> None:
    ts = float(created_at if created_at is not None else time.time())
    conn = get_connection()
    c = conn.cursor()
    try:
        cutoff = ts - (48 * 3600)
        c.execute("DELETE FROM chat_quota_events WHERE user_id = ? AND created_at < ?", (int(user_id), cutoff))
        c.execute(
            "INSERT INTO chat_quota_events (user_id, created_at) VALUES (?, ?)",
            (int(user_id), ts),
        )
        conn.commit()
    finally:
        conn.close()


def get_rolling_24h_quota_usage(user_id: int, window_seconds: int = 86400) -> Dict[str, Any]:
    cutoff = time.time() - float(window_seconds)
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute(
            "SELECT COUNT(*) AS cnt, MIN(created_at) AS oldest_ts FROM chat_quota_events WHERE user_id = ? AND created_at >= ?",
            (int(user_id), cutoff),
        )
        row = c.fetchone()
        if not row:
            return {"used": 0, "oldest_ts": None}
        used = int(row["cnt"] if isinstance(row, (dict, sqlite3.Row)) else row[0])
        oldest_ts = row["oldest_ts"] if isinstance(row, (dict, sqlite3.Row)) else row[1]
        return {"used": used, "oldest_ts": float(oldest_ts) if oldest_ts is not None else None}
    except Exception:
        return {"used": 0, "oldest_ts": None}
    finally:
        conn.close()


def record_membership_activation(user_id: int, username: str, key_hash: str, tier_id: str) -> None:
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute(
            "INSERT INTO membership_activations (user_id, username, key_hash, tier_id, activated_at, is_active) VALUES (?, ?, ?, ?, ?, 1)",
            (int(user_id), str(username or "").strip().lower(), str(key_hash)[:64], str(tier_id)[:24], time.time()),
        )
        conn.commit()
    finally:
        conn.close()


def upsert_subscription_key(
    key_code: str,
    key_hash: str,
    tier_id: str,
    duration_days: int = 20,
    status: str = "active",
    bound_user_id: Optional[int] = None,
    bound_username: str = "",
    activated_at: Optional[float] = None,
    expires_at: Optional[float] = None,
    created_by: str = "ig.ahmed.irl",
    note: str = "",
    renew_count: int = 0,
    duration_seconds: Optional[int] = None,
    timer_mode: str = "on_activation",
    is_gift: bool = False,
) -> Dict[str, Any]:
    now_ts = time.time()
    dur_days_clean = max(1, int(duration_days))
    dur_secs_clean = max(60, int(duration_seconds)) if duration_seconds is not None else (dur_days_clean * 86400)
    t_mode = "fixed_now" if str(timer_mode or "").strip().lower() == "fixed_now" else "on_activation"
    gift_flag = 1 if bool(is_gift) else 0
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT key_code, created_at FROM subscription_keys WHERE key_code = ? OR key_hash = ?", (key_code, key_hash))
        existing = c.fetchone()
        if existing:
            c.execute(
                """
                UPDATE subscription_keys
                SET tier_id = ?, duration_days = ?, duration_seconds = ?, timer_mode = ?, is_gift = ?,
                    status = ?, bound_user_id = ?, bound_username = ?,
                    activated_at = ?, expires_at = ?, note = ?, renew_count = ?, updated_at = ?
                WHERE key_code = ?
                """,
                (
                    str(tier_id)[:24],
                    dur_days_clean,
                    dur_secs_clean,
                    t_mode,
                    gift_flag,
                    str(status or "active")[:24],
                    int(bound_user_id) if bound_user_id is not None else None,
                    str(bound_username or "").strip().lower()[:64],
                    float(activated_at) if activated_at is not None else None,
                    float(expires_at) if expires_at is not None else None,
                    str(note or "").strip()[:240],
                    max(0, int(renew_count)),
                    now_ts,
                    existing["key_code"],
                ),
            )
            target_code = existing["key_code"]
        else:
            c.execute(
                """
                INSERT INTO subscription_keys (
                    key_code, key_hash, tier_id, duration_days, duration_seconds, timer_mode, is_gift,
                    status, bound_user_id, bound_username, activated_at, expires_at,
                    created_at, created_by, note, renew_count, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(key_code).strip().upper()[:64],
                    str(key_hash).strip()[:64],
                    str(tier_id)[:24],
                    dur_days_clean,
                    dur_secs_clean,
                    t_mode,
                    gift_flag,
                    str(status or "active")[:24],
                    int(bound_user_id) if bound_user_id is not None else None,
                    str(bound_username or "").strip().lower()[:64],
                    float(activated_at) if activated_at is not None else None,
                    float(expires_at) if expires_at is not None else None,
                    now_ts,
                    str(created_by or "ig.ahmed.irl").strip().lower()[:64],
                    str(note or "").strip()[:240],
                    max(0, int(renew_count)),
                    now_ts,
                ),
            )
            target_code = str(key_code).strip().upper()[:64]
        conn.commit()
        c.execute("SELECT * FROM subscription_keys WHERE key_code = ?", (target_code,))
        row = c.fetchone()
        return dict(row) if row else {}
    finally:
        conn.close()


def get_subscription_key_by_code(key_code: str) -> Optional[Dict[str, Any]]:
    norm = str(key_code or "").strip().upper()
    if not norm:
        return None
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT * FROM subscription_keys WHERE key_code = ?", (norm,))
        row = c.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_subscription_key_by_hash(key_hash: str) -> Optional[Dict[str, Any]]:
    h = str(key_hash or "").strip().lower()
    if not h:
        return None
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT * FROM subscription_keys WHERE key_hash = ?", (h,))
        row = c.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def list_subscription_keys(limit: int = 250) -> List[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT * FROM subscription_keys ORDER BY updated_at DESC, created_at DESC LIMIT ?", (max(1, min(1000, int(limit))),))
        return [dict(r) for r in c.fetchall()]
    finally:
        conn.close()


def update_subscription_key(key_code: str, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    norm = str(key_code or "").strip().upper()
    if not norm or not fields:
        return None
    allowed_cols = (
        "tier_id", "duration_days", "duration_seconds", "timer_mode", "is_gift",
        "status", "bound_user_id", "bound_username",
        "activated_at", "expires_at", "note", "renew_count",
    )
    if not any(k in fields for k in allowed_cols):
        return None
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT * FROM subscription_keys WHERE key_code = ?", (norm,))
        existing = c.fetchone()
        if not existing:
            return None
        merged = dict(existing)
        for col in allowed_cols:
            if col in fields:
                merged[col] = fields[col]
        now_ts = time.time()
        c.execute(
            """UPDATE subscription_keys
               SET tier_id = ?, duration_days = ?, duration_seconds = ?, timer_mode = ?,
                   is_gift = ?, status = ?, bound_user_id = ?, bound_username = ?,
                   activated_at = ?, expires_at = ?, note = ?, renew_count = ?, updated_at = ?
               WHERE key_code = ?""",
            (
                merged.get("tier_id"),
                merged.get("duration_days"),
                merged.get("duration_seconds"),
                merged.get("timer_mode"),
                merged.get("is_gift"),
                merged.get("status"),
                merged.get("bound_user_id"),
                merged.get("bound_username"),
                merged.get("activated_at"),
                merged.get("expires_at"),
                merged.get("note"),
                merged.get("renew_count"),
                now_ts,
                norm,
            ),
        )
        conn.commit()
        c.execute("SELECT * FROM subscription_keys WHERE key_code = ?", (norm,))
        row = c.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def delete_subscription_key(key_code: str) -> bool:
    norm = str(key_code or "").strip().upper()
    if not norm:
        return False
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("DELETE FROM subscription_keys WHERE key_code = ?", (norm,))
        affected = c.rowcount > 0
        conn.commit()
        return affected
    finally:
        conn.close()


def update_user_membership_by_username(username: str, membership_dict: Optional[Dict[str, Any]]) -> bool:
    uname = str(username or "").strip().lower()
    if not uname:
        return False
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT id, settings_json FROM users WHERE LOWER(username) = ?", (uname,))
        row = c.fetchone()
        if not row:
            return False
        uid = int(row["id"])
        try:
            settings = json.loads(row["settings_json"] or "{}")
            if not isinstance(settings, dict):
                settings = {}
        except Exception:
            settings = {}
        if membership_dict is None:
            settings.pop("membership", None)
        else:
            settings["membership"] = membership_dict
        c.execute("UPDATE users SET settings_json = ? WHERE id = ?", (json.dumps(settings), uid))
        conn.commit()
        return True
    finally:
        conn.close()


def get_user_by_username(username: str) -> Optional[Dict[str, Any]]:
    uname = str(username or "").strip().lower()
    if not uname:
        return None
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute(
            """
            SELECT id, username, display_name, settings_json, COALESCE(role, 'user') as role,
                   created_at, COALESCE(is_banned, 0) as is_banned, COALESCE(ban_reason, '') as ban_reason,
                   banned_at, last_login_at, last_seen_at, COALESCE(login_count, 0) as login_count,
                   COALESCE(last_device, '') as last_device
            FROM users WHERE LOWER(username) = ?
            """,
            (uname,),
        )
        row = c.fetchone()
        if not row:
            return None
        d = dict(row)
        try:
            d["settings"] = json.loads(d.get("settings_json") or "{}")
            if not isinstance(d["settings"], dict):
                d["settings"] = {}
        except Exception:
            d["settings"] = {}
        return d
    finally:
        conn.close()


def list_all_users_for_admin(limit: int = 500) -> List[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    cutoff_24h = time.time() - 86400
    try:
        c.execute(
            """
            SELECT u.id, u.username, u.display_name, u.settings_json,
                   COALESCE(u.role, 'user') as role, u.created_at,
                   COALESCE(u.is_banned, 0) as is_banned,
                   COALESCE(u.ban_reason, '') as ban_reason,
                   u.banned_at, u.last_login_at, u.last_seen_at,
                   COALESCE(u.login_count, 0) as login_count,
                   COALESCE(u.last_device, '') as last_device,
                   (SELECT COUNT(*) FROM chat_quota_events q WHERE q.user_id = u.id AND q.created_at >= ?) as chats_24h
            FROM users u
            ORDER BY COALESCE(u.last_seen_at, u.last_login_at, 0) DESC, u.id DESC
            LIMIT ?
            """,
            (cutoff_24h, max(1, min(1000, int(limit)))),
        )
        out: List[Dict[str, Any]] = []
        for r in c.fetchall():
            d = dict(r)
            try:
                d["settings"] = json.loads(d.get("settings_json") or "{}")
                if not isinstance(d["settings"], dict):
                    d["settings"] = {}
            except Exception:
                d["settings"] = {}
            out.append(d)
        return out
    finally:
        conn.close()


def set_user_ban_status(username: str, banned: bool, reason: str = "") -> Optional[Dict[str, Any]]:
    uname = str(username or "").strip().lower()
    if not uname:
        return None
    now_ts = time.time()
    clean_reason = str(reason or "").strip()[:200]
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT id, username FROM users WHERE LOWER(username) = ?", (uname,))
        row = c.fetchone()
        if not row:
            return None
        uid = int(row["id"])
        if banned:
            c.execute(
                "UPDATE users SET is_banned = 1, ban_reason = ?, banned_at = ? WHERE id = ?",
                (clean_reason, now_ts, uid),
            )
            c.execute("DELETE FROM auth_sessions WHERE user_id = ?", (uid,))
            c.execute(
                "INSERT OR REPLACE INTO user_revocations (username, revoked_before) VALUES (?, ?)",
                (uname, now_ts + 1.0),
            )
        else:
            c.execute(
                "UPDATE users SET is_banned = 0, ban_reason = '', banned_at = NULL WHERE id = ?",
                (uid,),
            )
            c.execute(
                "INSERT OR REPLACE INTO user_revocations (username, revoked_before) VALUES (?, ?)",
                (uname, now_ts - 0.5),
            )
        conn.commit()
    finally:
        conn.close()
    return get_user_by_username(uname)


def record_admin_audit(admin_username: str, action: str, target: str = "", details: str = "") -> None:
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute(
            "INSERT INTO admin_audit_logs (admin_username, action, target, details, created_at) VALUES (?, ?, ?, ?, ?)",
            (
                str(admin_username or "ig.ahmed.irl").strip().lower()[:64],
                str(action or "action").strip()[:64],
                str(target or "").strip()[:120],
                str(details or "").strip()[:300],
                time.time(),
            ),
        )
        conn.commit()
    except Exception:
        pass
    finally:
        conn.close()


def list_admin_audit_logs(limit: int = 60) -> List[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute(
            "SELECT id, admin_username, action, target, details, created_at FROM admin_audit_logs ORDER BY created_at DESC, id DESC LIMIT ?",
            (max(1, min(200, int(limit))),),
        )
        return [dict(r) for r in c.fetchall()]
    finally:
        conn.close()


# ===================================================================================
# DEDICATED CODING WORKSPACES / PROJECTS API
# ===================================================================================

def create_user_project(user_id: int, name: str, company: str = "", stack: str = "Python", path: str = "", description: str = "") -> Dict[str, Any]:
    project_id = f"proj_{secrets.token_hex(8)}"
    safe_slug = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in (name or "project").lower()).strip("_") or "project"
    user_proj_root = (_resolve_projects_root() / f"user_{int(user_id)}").resolve()
    user_proj_root.mkdir(parents=True, exist_ok=True)

    if not path:
        resolved_proj_path = (user_proj_root / safe_slug).resolve()
    else:
        # Keep backward-compatibility for explicit test paths when local, otherwise scope inside user_proj_root
        cand = Path(path)
        if not cand.is_absolute():
            resolved_proj_path = (user_proj_root / safe_slug).resolve()
        else:
            resolved_proj_path = cand
    path_str = str(resolved_proj_path)

    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        INSERT INTO projects (id, user_id, name, company, stack, path, description, is_pinned)
        VALUES (?, ?, ?, ?, ?, ?, ?, 0)
    """, (project_id, user_id, name.strip(), company.strip(), stack.strip(), path_str, description.strip()))

    thread_id = f"th_p_{project_id}"
    c.execute("""
        INSERT INTO threads (id, user_id, title, is_pinned)
        VALUES (?, ?, ?, 1)
    """, (thread_id, user_id, f"💻 {name} (Coding)"))

    conn.commit()
    conn.close()
    return {
        "id": project_id,
        "name": name,
        "company": company,
        "stack": stack,
        "path": path_str,
        "description": description,
        "thread_id": thread_id
    }


def get_user_projects(user_id: int) -> List[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        SELECT id, name, company, stack, path, description, is_pinned, created_at, updated_at
        FROM projects
        WHERE user_id = ?
        ORDER BY is_pinned DESC, updated_at DESC
    """, (user_id,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def pin_user_project(user_id: int, project_id: str, is_pinned: bool) -> bool:
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "UPDATE projects SET is_pinned = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND user_id = ?",
        (1 if is_pinned else 0, project_id, user_id)
    )
    affected = c.rowcount > 0
    conn.commit()
    conn.close()
    return affected


def rename_user_project(user_id: int, project_id: str, new_name: str) -> bool:
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "UPDATE projects SET name = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND user_id = ?",
        (new_name.strip(), project_id, user_id)
    )
    affected = c.rowcount > 0
    conn.commit()
    conn.close()
    return affected


def delete_user_project(user_id: int, project_id: str) -> bool:
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM projects WHERE id = ? AND user_id = ?", (project_id, user_id))
    affected = c.rowcount > 0
    conn.commit()
    conn.close()
    return affected


def set_user_role(user_id: int, role: str) -> bool:
    """Assigns a verified role ('admin', 'developer', 'user') to a user."""
    if role not in ("admin", "developer", "user"):
        return False
    conn = get_connection()
    c = conn.cursor()
    c.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
    conn.commit()
    conn.close()
    return True


# ===================================================================================
# DATABASE BACKUP & MIGRATION API (SERVER-SIDE ADMIN / CLI ONLY)
# ===================================================================================

def export_database_backup(backup_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Server-side administrative backup snapshot (never exposed to browser clients).
    """
    conn = get_connection()
    c = conn.cursor()
    table_queries = {
        "users": "SELECT id, username, display_name, settings_json, role, created_at FROM users",
        "threads": "SELECT * FROM threads",
        "messages": "SELECT * FROM messages",
        "user_memories": "SELECT * FROM user_memories",
        "projects": "SELECT * FROM projects",
    }
    snapshot: Dict[str, Any] = {
        "schema_version": 2,
        "exported_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "storage_status": get_storage_status(),
        "tables": {}
    }
    for tbl, query_sql in table_queries.items():
        c.execute(query_sql)
        snapshot["tables"][tbl] = [dict(r) for r in c.fetchall()]
    conn.close()

    if backup_path:
        target = Path(backup_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
    return snapshot


def import_database_backup(snapshot: Dict[str, Any]) -> Dict[str, int]:
    """Idempotently imports non-credential workspace records from a backup snapshot."""
    tables = snapshot.get("tables", {})
    counts: Dict[str, int] = {"users": len(tables.get("users", []))}
    conn = get_connection()
    if isinstance(conn, _RemoteLibSQLConnection):
        conn.buffer_writes = True
    c = conn.cursor()
    try:
        for t in tables.get("threads", []):
            c.execute("""
                INSERT OR IGNORE INTO threads (id, user_id, title, is_pinned, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                t["id"], t["user_id"], t["title"], t.get("is_pinned", 0),
                t.get("created_at"), t.get("updated_at")
            ))
        counts["threads"] = len(tables.get("threads", []))

        for m in tables.get("messages", []):
            c.execute("""
                INSERT OR IGNORE INTO messages (id, thread_id, user_id, role, content, tools_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                m["id"], m["thread_id"], m["user_id"], m["role"],
                m["content"], m.get("tools_json"), m.get("created_at")
            ))
        counts["messages"] = len(tables.get("messages", []))

        for mem in tables.get("user_memories", []):
            c.execute("""
                INSERT OR IGNORE INTO user_memories (id, user_id, key, value, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (
                mem["id"], mem["user_id"], mem["key"], mem["value"], mem.get("created_at")
            ))
        counts["user_memories"] = len(tables.get("user_memories", []))

        for p in tables.get("projects", []):
            c.execute("""
                INSERT OR IGNORE INTO projects (id, user_id, name, company, stack, path, description, is_pinned, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                p["id"], p["user_id"], p["name"], p.get("company", ""),
                p.get("stack", "Python"), p.get("path", ""), p.get("description", ""),
                p.get("is_pinned", 0), p.get("created_at"), p.get("updated_at")
            ))
        counts["projects"] = len(tables.get("projects", []))

        conn.commit()
    finally:
        conn.close()
    return counts


# ===================================================================================
# CSRF & CREDENTIAL-FREE SIGNED WORKSPACE VAULT
# ===================================================================================

def compute_csrf_token(session_token: str) -> str:
    """Computes a deterministic per-session CSRF token using a non-public installation secret."""
    secret_seed = _get_or_create_secret("AURA_CSRF_SECRET", "csrf_secret")
    return hmac.new(
        secret_seed.encode("utf-8"),
        session_token.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()[:32]


def verify_csrf_token(session_token: str, csrf_token: str) -> bool:
    """Constant-time verification of a per-session CSRF token."""
    if not session_token or not csrf_token:
        return False
    expected = compute_csrf_token(session_token)
    return hmac.compare_digest(expected, csrf_token.strip())


def compute_vault_signature(payload_json: str) -> str:
    """Computes an HMAC-SHA256 signature using a non-public installation/env secret."""
    secret_seed = _get_or_create_secret("AURA_VAULT_SECRET", "vault_secret")
    return hmac.new(
        secret_seed.encode("utf-8"),
        payload_json.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()


def export_user_vault(user_id: int) -> Optional[Dict[str, Any]]:
    """
    Exports a signed, CREDENTIAL-FREE snapshot of a user's threads, messages,
    memories, and projects.
    SECURITY INVARIANT: NEVER includes password_hash, salt, or session tokens!
    """
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute(
            "SELECT id, username, display_name, settings_json, created_at FROM users WHERE id = ?",
            (user_id,)
        )
        u_row = c.fetchone()
        if not u_row:
            return None
        raw_settings_str = u_row["settings_json"] or "{}"
        try:
            parsed_st = json.loads(raw_settings_str)
            if isinstance(parsed_st, dict):
                parsed_st.pop("byok_encrypted", None)
                if isinstance(parsed_st.get("brain_settings"), dict):
                    parsed_st["brain_settings"].pop("api_key", None)
                safe_settings_str = json.dumps(parsed_st)
            else:
                safe_settings_str = "{}"
        except Exception:
            safe_settings_str = "{}"
        user_public = {
            "id": u_row["id"],
            "username": u_row["username"],
            "display_name": u_row["display_name"],
            "settings_json": safe_settings_str,
            "created_at": u_row["created_at"],
        }

        c.execute("SELECT id, title, is_pinned, created_at, updated_at FROM threads WHERE user_id = ?", (user_id,))
        threads = [dict(r) for r in c.fetchall()]

        c.execute("SELECT thread_id, role, content, tools_json, created_at FROM messages WHERE user_id = ? ORDER BY id ASC", (user_id,))
        messages = [dict(r) for r in c.fetchall()]

        c.execute("SELECT key, value, created_at FROM user_memories WHERE user_id = ?", (user_id,))
        memories = [dict(r) for r in c.fetchall()]

        c.execute("SELECT id, name, company, stack, path, description, is_pinned, created_at, updated_at FROM projects WHERE user_id = ?", (user_id,))
        projects = [dict(r) for r in c.fetchall()]

        try:
            c.execute("SELECT id, item_type, title, statement, source_provenance, confidence, scope, why_remembered, status, conflict_note, last_confirmed, created_at FROM aura_project_twin WHERE user_id = ?", (user_id,))
            project_twin = [dict(r) for r in c.fetchall()]
        except Exception:
            project_twin = []

        try:
            c.execute("SELECT artifact_id, thread_id, artifact_type, title, format, content, lineage_json, validation_status, version, created_at FROM aura_artifact_mesh WHERE user_id = ? ORDER BY created_at DESC LIMIT 60", (user_id,))
            artifacts = [dict(r) for r in c.fetchall()]
        except Exception:
            artifacts = []

        payload = {
            "user": user_public,
            "threads": threads,
            "messages": messages,
            "user_memories": memories,
            "projects": projects,
            "project_twin": project_twin,
            "artifacts": artifacts,
        }
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        sig = compute_vault_signature(canonical)
        return {
            "version": 2,
            "username": user_public["username"],
            "credentials_excluded": True,
            "payload": payload,
            "signature": sig
        }
    finally:
        conn.close()


def restore_user_vault(vault_envelope: Any, authenticated_user_id: Optional[int] = None) -> bool:
    """
    Verifies the HMAC-SHA256 signature of a credential-free user vault envelope and
    restores workspace threads, messages, memories, and projects ONLY for an ALREADY
    EXISTING / AUTHENTICATED user account.
    SECURITY INVARIANTS:
    - NEVER creates user accounts or modifies password hashes / roles.
    - NEVER imports or resurrects session tokens.
    - In Vercel serverless, requires AURA_VAULT_SECRET to be explicitly configured.
    """
    if os.environ.get("VERCEL") and not os.environ.get("AURA_VAULT_SECRET", "").strip():
        return False
    if not vault_envelope:
        return False
    if isinstance(vault_envelope, str):
        try:
            vault_envelope = json.loads(vault_envelope)
        except Exception:
            return False
    if not isinstance(vault_envelope, dict):
        return False

    payload = vault_envelope.get("payload")
    sig = vault_envelope.get("signature", "")
    if not isinstance(payload, dict) or not sig or not isinstance(sig, str):
        return False

    # Reject legacy/forged vaults that attempt to smuggle credentials or sessions
    u = payload.get("user")
    if not isinstance(u, dict) or not u.get("username"):
        return False
    if "password_hash" in u or "salt" in u or "sessions" in payload:
        return False

    try:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    except Exception:
        return False

    expected_sig = compute_vault_signature(canonical)
    if not hmac.compare_digest(expected_sig, sig):
        return False

    username = str(u["username"]).strip().lower()
    conn = get_connection()
    if isinstance(conn, _RemoteLibSQLConnection):
        conn.buffer_writes = True
    c = conn.cursor()
    try:
        if authenticated_user_id is not None:
            c.execute("SELECT id, username FROM users WHERE id = ?", (authenticated_user_id,))
            existing = c.fetchone()
            if not existing or str(existing["username"]).lower() != username:
                return False
            target_user_id = int(existing["id"])
        else:
            c.execute("SELECT id FROM users WHERE username = ?", (username,))
            existing = c.fetchone()
            if not existing:
                # Never create unauthenticated accounts from vault payloads
                return False
            target_user_id = int(existing["id"])

        # Restore verified server-signed membership & engineering rules on serverless cold starts
        try:
            vault_settings = json.loads(u.get("settings_json") or "{}")
            if isinstance(vault_settings, dict) and (vault_settings.get("membership") or vault_settings.get("aura_rules")):
                c.execute("SELECT settings_json FROM users WHERE id = ?", (target_user_id,))
                cur_s_row = c.fetchone()
                cur_s = json.loads((cur_s_row["settings_json"] if cur_s_row else "{}") or "{}")
                if not isinstance(cur_s, dict):
                    cur_s = {}
                changed = False
                if not cur_s.get("membership") and isinstance(vault_settings.get("membership"), dict):
                    cur_s["membership"] = vault_settings["membership"]
                    changed = True
                if not cur_s.get("aura_rules") and isinstance(vault_settings.get("aura_rules"), str):
                    cur_s["aura_rules"] = vault_settings["aura_rules"][:6000]
                    changed = True
                if changed:
                    c.execute("UPDATE users SET settings_json = ? WHERE id = ?", (json.dumps(cur_s), target_user_id))
        except Exception:
            pass

        for t in payload.get("threads", []):
            if isinstance(t, dict) and t.get("id") and t.get("title"):
                safe_tid = "".join(ch for ch in str(t["id"]) if ch.isalnum() or ch in ("_", "-"))[:64]
                if not safe_tid:
                    continue
                c.execute("SELECT user_id FROM threads WHERE id = ?", (safe_tid,))
                owner_row = c.fetchone()
                if owner_row and owner_row["user_id"] != target_user_id:
                    continue
                c.execute("""
                    INSERT OR IGNORE INTO threads (id, user_id, title, is_pinned)
                    VALUES (?, ?, ?, ?)
                """, (safe_tid, target_user_id, str(t["title"])[:120], int(t.get("is_pinned", 0))))

                c.execute("SELECT COUNT(*) as cnt FROM messages WHERE thread_id = ? AND user_id = ?", (safe_tid, target_user_id))
                cnt_row = c.fetchone()
                existing_cnt = (cnt_row["cnt"] if isinstance(cnt_row, (dict, sqlite3.Row)) else cnt_row[0]) if cnt_row else 0
                t_msgs = [m for m in payload.get("messages", []) if isinstance(m, dict) and m.get("thread_id") == t.get("id")]
                if existing_cnt == 0 and t_msgs:
                    for m in t_msgs:
                        c.execute("""
                            INSERT INTO messages (thread_id, user_id, role, content, tools_json)
                            VALUES (?, ?, ?, ?, ?)
                        """, (safe_tid, target_user_id, str(m.get("role", "user")), str(m.get("content", "")), m.get("tools_json")))

        for mem in payload.get("user_memories", []):
            if isinstance(mem, dict) and mem.get("key"):
                c.execute("""
                    INSERT OR IGNORE INTO user_memories (user_id, key, value)
                    VALUES (?, ?, ?)
                """, (target_user_id, str(mem["key"]), str(mem.get("value", ""))))

        for p in payload.get("projects", []):
            if isinstance(p, dict) and p.get("id") and p.get("name"):
                safe_pid = "".join(ch for ch in str(p["id"]) if ch.isalnum() or ch in ("_", "-"))[:64]
                if not safe_pid:
                    continue
                c.execute("SELECT user_id FROM projects WHERE id = ?", (safe_pid,))
                p_owner = c.fetchone()
                if p_owner and p_owner["user_id"] != target_user_id:
                    continue
                c.execute("""
                    INSERT OR IGNORE INTO projects (id, user_id, name, company, stack, path, description, is_pinned)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    safe_pid, target_user_id, str(p["name"]), str(p.get("company", "")),
                    str(p.get("stack", "Python")), str(p.get("path", "")), str(p.get("description", "")),
                    int(p.get("is_pinned", 0))
                ))

        for pt in payload.get("project_twin", []):
            if isinstance(pt, dict) and pt.get("id") and pt.get("title") and pt.get("statement"):
                safe_ptid = "".join(ch for ch in str(pt["id"]) if ch.isalnum() or ch in ("_", "-"))[:64]
                if not safe_ptid:
                    continue
                c.execute("SELECT user_id FROM aura_project_twin WHERE id = ?", (safe_ptid,))
                pt_owner = c.fetchone()
                if pt_owner and pt_owner["user_id"] != target_user_id:
                    continue
                c.execute("""
                    INSERT OR IGNORE INTO aura_project_twin
                    (id, user_id, item_type, title, statement, source_provenance, confidence, scope, why_remembered, status, conflict_note, last_confirmed)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    safe_ptid, target_user_id, str(pt.get("item_type", "DECISION"))[:32],
                    str(pt["title"])[:140], str(pt["statement"])[:1200],
                    str(pt.get("source_provenance", "Vault Restore"))[:140],
                    str(pt.get("confidence", "High"))[:24], str(pt.get("scope", "workspace"))[:32],
                    str(pt.get("why_remembered", ""))[:300], str(pt.get("status", "active"))[:24],
                    str(pt.get("conflict_note", ""))[:240], str(pt.get("last_confirmed", ""))[:40],
                ))

        for art in payload.get("artifacts", []):
            if isinstance(art, dict) and art.get("artifact_id") and art.get("title") and art.get("content"):
                safe_aid = "".join(ch for ch in str(art["artifact_id"]) if ch.isalnum() or ch in ("_", "-"))[:64]
                if not safe_aid:
                    continue
                c.execute("SELECT user_id FROM aura_artifact_mesh WHERE artifact_id = ?", (safe_aid,))
                a_owner = c.fetchone()
                if a_owner and a_owner["user_id"] != target_user_id:
                    continue
                c.execute("""
                    INSERT OR IGNORE INTO aura_artifact_mesh
                    (artifact_id, user_id, thread_id, artifact_type, title, format, content, lineage_json, validation_status, version)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    safe_aid, target_user_id, str(art.get("thread_id", "default"))[:64],
                    str(art.get("artifact_type", "specification"))[:40], str(art["title"])[:160],
                    str(art.get("format", "markdown"))[:24], str(art["content"])[:64000],
                    str(art.get("lineage_json", "{}"))[:4000], str(art.get("validation_status", "verified"))[:32],
                    int(art.get("version", 1) or 1),
                ))

        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()


def sync_user_history(
    authenticated_user_id: int,
    owner_username: str,
    threads: Optional[List[Dict[str, Any]]] = None,
    messages: Optional[List[Dict[str, Any]]] = None,
    user_memories: Optional[List[Dict[str, Any]]] = None,
    projects: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Strictly tenant-scoped history synchronization for an ALREADY authenticated user.
    Used when ephemeral cloud containers reset /tmp SQLite or when importing a user's
    portable backup archive. Rejects cross-user payloads and namespaces colliding IDs.
    """
    conn = get_connection()
    if isinstance(conn, _RemoteLibSQLConnection):
        conn.buffer_writes = True
    c = conn.cursor()
    try:
        c.execute("SELECT id, username FROM users WHERE id = ?", (int(authenticated_user_id),))
        existing = c.fetchone()
        if not existing:
            return {"success": False, "error": "Authenticated account not found", "status": 401}
        actual_uname = str(existing["username"]).strip().lower()
        req_uname = str(owner_username or "").strip().lower()
        if req_uname and req_uname != actual_uname:
            return {"success": False, "error": "Forbidden: Cross-account history payload rejected", "status": 403}

        target_uid = int(existing["id"])
        restored_threads = 0
        restored_messages = 0
        id_remap: Dict[str, str] = {}

        for t in (threads or [])[:5000]:
            if not isinstance(t, dict) or not t.get("id"):
                continue
            raw_tid = str(t["id"])
            safe_tid = "".join(ch for ch in raw_tid if ch.isalnum() or ch in ("_", "-"))[:64]
            if not safe_tid:
                continue
            c.execute("SELECT user_id FROM threads WHERE id = ?", (safe_tid,))
            owner_row = c.fetchone()
            if owner_row and int(owner_row["user_id"]) != target_uid:
                safe_tid = f"th_{target_uid}_{safe_tid}"[:64]
            id_remap[raw_tid] = safe_tid

            title = str(t.get("title") or "Saved Conversation").strip()[:120] or "Saved Conversation"
            is_pinned = int(bool(t.get("is_pinned", 0)))
            updated_at = str(t.get("updated_at") or datetime.datetime.now(datetime.timezone.utc).isoformat())[:32]
            c.execute("""
                INSERT OR IGNORE INTO threads (id, user_id, title, is_pinned, updated_at)
                VALUES (?, ?, ?, ?, ?)
            """, (safe_tid, target_uid, title, is_pinned, updated_at))
            if c.rowcount > 0:
                restored_threads += 1

        msgs_by_tid: Dict[str, List[Dict[str, Any]]] = {}
        for m in (messages or [])[:50000]:
            if not isinstance(m, dict) or not m.get("thread_id"):
                continue
            raw_tid = str(m["thread_id"])
            mapped_tid = id_remap.get(raw_tid)
            if not mapped_tid:
                safe_tid = "".join(ch for ch in raw_tid if ch.isalnum() or ch in ("_", "-"))[:64]
                if not safe_tid:
                    continue
                c.execute("SELECT user_id FROM threads WHERE id = ?", (safe_tid,))
                owner_row = c.fetchone()
                if owner_row and int(owner_row["user_id"]) != target_uid:
                    safe_tid = f"th_{target_uid}_{safe_tid}"[:64]
                c.execute("INSERT OR IGNORE INTO threads (id, user_id, title) VALUES (?, ?, ?)", (safe_tid, target_uid, "Restored Conversation"))
                mapped_tid = safe_tid
                id_remap[raw_tid] = safe_tid
            msgs_by_tid.setdefault(mapped_tid, []).append(m)

        for mapped_tid, t_msgs in msgs_by_tid.items():
            c.execute("SELECT COUNT(*) as cnt FROM messages WHERE thread_id = ? AND user_id = ?", (mapped_tid, target_uid))
            cnt_row = c.fetchone()
            existing_cnt = int((cnt_row["cnt"] if isinstance(cnt_row, (dict, sqlite3.Row)) else cnt_row[0]) if cnt_row else 0)
            # Only append slice beyond what already exists on this container
            if len(t_msgs) > existing_cnt:
                for m in t_msgs[existing_cnt:]:
                    tools_json = m.get("tools_json")
                    if tools_json is None and isinstance(m.get("tools"), list) and m.get("tools"):
                        tools_json = json.dumps(m["tools"])
                    c.execute("""
                        INSERT INTO messages (thread_id, user_id, role, content, tools_json)
                        VALUES (?, ?, ?, ?, ?)
                    """, (
                        mapped_tid,
                        target_uid,
                        str(m.get("role", "user"))[:24],
                        str(m.get("content", "")),
                        tools_json,
                    ))
                    restored_messages += 1

        for mem in (user_memories or [])[:500]:
            if isinstance(mem, dict) and mem.get("key"):
                c.execute("""
                    INSERT OR IGNORE INTO user_memories (user_id, key, value)
                    VALUES (?, ?, ?)
                """, (target_uid, str(mem["key"])[:120], str(mem.get("value", ""))[:4000]))

        for p in (projects or [])[:200]:
            if isinstance(p, dict) and p.get("id") and p.get("name"):
                safe_pid = "".join(ch for ch in str(p["id"]) if ch.isalnum() or ch in ("_", "-"))[:64]
                if not safe_pid:
                    continue
                c.execute("SELECT user_id FROM projects WHERE id = ?", (safe_pid,))
                p_owner = c.fetchone()
                if p_owner and int(p_owner["user_id"]) != target_uid:
                    safe_pid = f"p_{target_uid}_{safe_pid}"[:64]
                c.execute("""
                    INSERT OR IGNORE INTO projects (id, user_id, name, company, stack, path, description, is_pinned)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    safe_pid, target_uid, str(p["name"])[:100], str(p.get("company", ""))[:100],
                    str(p.get("stack", "Python"))[:80], str(p.get("path", ""))[:260], str(p.get("description", ""))[:500],
                    int(bool(p.get("is_pinned", 0))),
                ))

        conn.commit()
        return {
            "success": True,
            "restored_threads": restored_threads,
            "restored_messages": restored_messages,
        }
    except Exception as exc:
        return {"success": False, "error": str(exc), "status": 500}
    finally:
        conn.close()


# ===================================================================================
# COMPLAINTS, BUG REPORTS & STRUCTURED ACTION PLANNING ENGINE
# ===================================================================================

_REPORT_TRACKS = {
    "bug": ("Core Engineering", "24h SLA", "Reproduce failure trace & add automated regression test"),
    "ui": ("Design & Experience Studio", "24h SLA", "Audit responsive layout, glass contrast & interaction polish"),
    "feature": ("Product Roadmap Council", "48h SLA", "Scope architecture spec, zero-cost feasibility & sprint milestone"),
    "billing": ("Owner Membership Desk (@ig.ahmed.irl)", "4h Priority SLA", "Verify activation key timer, quota ledger & instant renewal"),
    "ai": ("AURA Brain & Model Engineering", "24h SLA", "Evaluate prompt routing, reasoning depth & self-healing guardrails"),
    "security": ("Security & Data Vault Ops", "2h Critical SLA", "Audit scrypt auth, CSP/CORS boundaries & tenant isolation"),
}


def build_report_action_plan(category: str, severity: str, title: str, description: str) -> Dict[str, Any]:
    """Generates a deterministic engineering resolution plan for every complaint/report."""
    cat = str(category or "bug").strip().lower()
    if cat not in _REPORT_TRACKS:
        cat = "bug"
    sev = str(severity or "medium").strip().lower()
    if sev not in ("critical", "high", "medium", "low"):
        sev = "medium"
    track, default_sla, core_step = _REPORT_TRACKS[cat]
    sla = "2h Emergency SLA" if sev == "critical" else ("8h High-Priority SLA" if sev == "high" else default_sla)
    summary_hint = (str(title or "").strip() or str(description or "").strip())[:90]
    steps = [
        {
            "id": "step_1",
            "title": "Automated Diagnostics & Ticket Triage",
            "detail": f"Captured ticket context ({cat.upper()} / {sev.upper()}) and routed directly to {track}.",
            "status": "done",
        },
        {
            "id": "step_2",
            "title": "Root-Cause Engineering Audit",
            "detail": f"{core_step} for: \"{summary_hint}\".",
            "status": "in_progress",
        },
        {
            "id": "step_3",
            "title": "Patch Implementation & Automated Test Verification",
            "detail": "Apply surgical fix, run full pytest + JS runtime regression suite, and verify zero side-effects.",
            "status": "pending",
        },
        {
            "id": "step_4",
            "title": "Production Release & Member Confirmation",
            "detail": "Deploy live to aura-agent.xyz and notify member with Owner resolution note.",
            "status": "pending",
        },
    ]
    return {
        "track": track,
        "sla": sla,
        "priority": sev.upper(),
        "steps": steps,
    }


def create_user_report(
    user_id: int,
    username: str,
    category: str,
    severity: str,
    title: str,
    description: str,
    diagnostics: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    clean_title = str(title or "").strip()[:140]
    clean_desc = str(description or "").strip()[:4000]
    if len(clean_title) < 3:
        return {"success": False, "error": "Please enter a clear title (at least 3 characters)."}
    if len(clean_desc) < 8:
        return {"success": False, "error": "Please describe the complaint or report (at least 8 characters)."}

    cat = str(category or "bug").strip().lower()[:32]
    if cat not in _REPORT_TRACKS:
        cat = "bug"
    sev = str(severity or "medium").strip().lower()[:16]
    if sev not in ("critical", "high", "medium", "low"):
        sev = "medium"

    report_id = f"AURA-RPT-{secrets.token_hex(3).upper()}"
    now_ts = time.time()
    plan = build_report_action_plan(cat, sev, clean_title, clean_desc)
    diag_safe = diagnostics if isinstance(diagnostics, dict) else {}

    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute(
            """
            INSERT INTO user_reports
            (id, user_id, username, category, severity, title, description, diagnostics_json, status, action_plan_json, admin_reply, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'planned', ?, '', ?, ?)
            """,
            (
                report_id,
                int(user_id),
                str(username or "").strip().lower()[:64],
                cat,
                sev,
                clean_title,
                clean_desc,
                json.dumps(diag_safe)[:4000],
                json.dumps(plan),
                now_ts,
                now_ts,
            ),
        )
        conn.commit()
        return {
            "success": True,
            "report": {
                "id": report_id,
                "user_id": int(user_id),
                "username": str(username or "").strip().lower(),
                "category": cat,
                "severity": sev,
                "title": clean_title,
                "description": clean_desc,
                "diagnostics": diag_safe,
                "status": "planned",
                "action_plan": plan,
                "admin_reply": "",
                "created_at": now_ts,
                "updated_at": now_ts,
            },
        }
    finally:
        conn.close()


def _row_to_report_dict(row: Any) -> Dict[str, Any]:
    try:
        plan = json.loads(row["action_plan_json"] or "{}")
    except Exception:
        plan = {}
    try:
        diag = json.loads(row["diagnostics_json"] or "{}")
    except Exception:
        diag = {}
    return {
        "id": row["id"],
        "user_id": int(row["user_id"]),
        "username": row["username"],
        "category": row["category"],
        "severity": row["severity"],
        "title": row["title"],
        "description": row["description"],
        "diagnostics": diag,
        "status": row["status"],
        "action_plan": plan,
        "admin_reply": row["admin_reply"] or "",
        "created_at": float(row["created_at"] or 0),
        "updated_at": float(row["updated_at"] or 0),
    }


def list_user_reports(user_id: Optional[int] = None, status: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    try:
        status_clean = str(status).strip().lower() if status else ""
        if status_clean == "all":
            status_clean = ""
        row_limit = max(1, min(int(limit or 100), 300))
        if user_id is not None and status_clean:
            c.execute(
                "SELECT * FROM user_reports WHERE user_id = ? AND status = ? ORDER BY created_at DESC LIMIT ?",
                (int(user_id), status_clean, row_limit),
            )
        elif user_id is not None:
            c.execute(
                "SELECT * FROM user_reports WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
                (int(user_id), row_limit),
            )
        elif status_clean:
            c.execute(
                "SELECT * FROM user_reports WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                (status_clean, row_limit),
            )
        else:
            c.execute(
                "SELECT * FROM user_reports ORDER BY created_at DESC LIMIT ?",
                (row_limit,),
            )
        return [_row_to_report_dict(r) for r in c.fetchall()]
    finally:
        conn.close()


def update_user_report(
    report_id: str,
    status: Optional[str] = None,
    admin_reply: Optional[str] = None,
    action_plan: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    rid = str(report_id or "").strip().upper()
    if not rid:
        return {"success": False, "error": "Report ID is required."}
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT * FROM user_reports WHERE id = ?", (rid,))
        row = c.fetchone()
        if not row:
            return {"success": False, "error": f"Report {rid} not found."}
        cur_status = str(row["status"] or "planned")
        new_status = cur_status
        if status and str(status).strip().lower() in ("submitted", "triage", "planned", "in_progress", "resolved", "closed"):
            new_status = str(status).strip().lower()
        new_reply = str(admin_reply).strip()[:2000] if admin_reply is not None else str(row["admin_reply"] or "")
        try:
            plan_obj = json.loads(row["action_plan_json"] or "{}")
        except Exception:
            plan_obj = {}
        if isinstance(action_plan, dict):
            plan_obj = action_plan
        elif new_status in ("resolved", "closed") and isinstance(plan_obj.get("steps"), list):
            for st in plan_obj["steps"]:
                if isinstance(st, dict):
                    st["status"] = "done"
        elif new_status == "in_progress" and isinstance(plan_obj.get("steps"), list):
            for idx, st in enumerate(plan_obj["steps"]):
                if isinstance(st, dict):
                    st["status"] = "done" if idx < 2 else ("in_progress" if idx == 2 else "pending")
        now_ts = time.time()
        c.execute(
            "UPDATE user_reports SET status = ?, admin_reply = ?, action_plan_json = ?, updated_at = ? WHERE id = ?",
            (new_status, new_reply, json.dumps(plan_obj), now_ts, rid),
        )
        conn.commit()
        c.execute("SELECT * FROM user_reports WHERE id = ?", (rid,))
        updated = c.fetchone()
        return {"success": True, "report": _row_to_report_dict(updated)}
    finally:
        conn.close()


# ===================================================================================
# SELF-HEALING MISTAKE-PREVENTION MEMORY (NEVER REPEAT A FIXED BUG TWICE)
# ===================================================================================

def record_mistake_lesson(
    user_id: int,
    error_signature: str,
    root_cause: str,
    verified_fix: str,
    prevention_rule: str,
    project_scope: str = "workspace",
) -> Dict[str, Any]:
    sig = str(error_signature or "").strip()[:180]
    if not sig:
        return {"success": False, "error": "error_signature required"}
    now_ts = time.time()
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT id, occurrences, resolved_count FROM mistake_memory WHERE user_id = ? AND error_signature = ?", (int(user_id), sig))
        existing = c.fetchone()
        if existing:
            c.execute(
                """
                UPDATE mistake_memory
                SET root_cause = ?, verified_fix = ?, prevention_rule = ?, project_scope = ?,
                    occurrences = occurrences + 1, resolved_count = resolved_count + 1, last_seen_at = ?
                WHERE id = ?
                """,
                (
                    str(root_cause or "")[:600],
                    str(verified_fix or "")[:800],
                    str(prevention_rule or "")[:600],
                    str(project_scope or "workspace")[:80],
                    now_ts,
                    int(existing["id"]),
                ),
            )
            lesson_id = int(existing["id"])
        else:
            c.execute(
                """
                INSERT INTO mistake_memory
                (user_id, project_scope, error_signature, root_cause, verified_fix, prevention_rule, occurrences, resolved_count, last_seen_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 1, 1, ?, ?)
                """,
                (
                    int(user_id),
                    str(project_scope or "workspace")[:80],
                    sig,
                    str(root_cause or "")[:600],
                    str(verified_fix or "")[:800],
                    str(prevention_rule or "")[:600],
                    now_ts,
                    now_ts,
                ),
            )
            lesson_id = int(c.lastrowid)
        conn.commit()
        return {"success": True, "id": lesson_id, "error_signature": sig}
    finally:
        conn.close()


def list_mistake_lessons(user_id: int, limit: int = 30) -> List[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute(
            "SELECT * FROM mistake_memory WHERE user_id = ? ORDER BY last_seen_at DESC LIMIT ?",
            (int(user_id), max(1, min(int(limit or 30), 100))),
        )
        return [
            {
                "id": int(r["id"]),
                "project_scope": r["project_scope"],
                "error_signature": r["error_signature"],
                "root_cause": r["root_cause"],
                "verified_fix": r["verified_fix"],
                "prevention_rule": r["prevention_rule"],
                "occurrences": int(r["occurrences"] or 1),
                "resolved_count": int(r["resolved_count"] or 1),
                "last_seen_at": float(r["last_seen_at"] or 0),
                "created_at": float(r["created_at"] or 0),
            }
            for r in c.fetchall()
        ]
    finally:
        conn.close()


def build_mistake_prevention_prompt(user_id: int, limit: int = 10) -> str:
    lessons = list_mistake_lessons(user_id, limit=limit)
    if not lessons:
        return ""
    lines = ["[SELF-HEALING MISTAKE-PREVENTION MEMORY — NEVER REPEAT THESE PAST ERRORS]:"]
    for item in lessons[:limit]:
        lines.append(f"- Avoid `{item['error_signature']}`: {item['prevention_rule']} (Verified fix: {item['verified_fix']})")
    return "\n".join(lines)


# ===================================================================================
# FULL OWNER SUPER-ADMIN USER & SYSTEM CONTROLS
# ===================================================================================

def get_system_config(key: str, default: Any = None) -> Any:
    k = str(key or "").strip()[:64]
    if not k:
        return default
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT value_json FROM system_config WHERE key = ?", (k,))
        row = c.fetchone()
        if not row:
            return default
        return json.loads(row["value_json"] or "{}")
    except Exception:
        return default
    finally:
        conn.close()


def set_system_config(key: str, value: Any) -> bool:
    k = str(key or "").strip()[:64]
    if not k:
        return False
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute(
            "INSERT OR REPLACE INTO system_config (key, value_json, updated_at) VALUES (?, ?, ?)",
            (k, json.dumps(value), time.time()),
        )
        conn.commit()
        return True
    finally:
        conn.close()


def admin_delete_user_by_username(username: str) -> bool:
    uname = str(username or "").strip().lower().lstrip("@")
    if not uname:
        return False
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT id FROM users WHERE username = ?", (uname,))
        row = c.fetchone()
        if not row:
            return False
        uid = int(row["id"])
        c.execute("DELETE FROM auth_sessions WHERE user_id = ?", (uid,))
        c.execute("DELETE FROM messages WHERE user_id = ?", (uid,))
        c.execute("DELETE FROM threads WHERE user_id = ?", (uid,))
        c.execute("DELETE FROM user_memories WHERE user_id = ?", (uid,))
        c.execute("DELETE FROM users WHERE id = ?", (uid,))
        c.execute("INSERT OR REPLACE INTO user_revocations (username, revoked_before) VALUES (?, ?)", (uname, time.time() + 1.0))
        conn.commit()
        return True
    finally:
        conn.close()


def admin_reset_user_password(username: str, new_password: str) -> Dict[str, Any]:
    uname = str(username or "").strip().lower().lstrip("@")
    ok_pw, pw_err = validate_password_strength(new_password)
    if not ok_pw:
        return {"success": False, "error": pw_err}
    new_hash, new_salt = hash_password(new_password)
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT id FROM users WHERE username = ?", (uname,))
        row = c.fetchone()
        if not row:
            return {"success": False, "error": f"User @{uname} not found."}
        uid = int(row["id"])
        c.execute("UPDATE users SET password_hash = ?, salt = ? WHERE id = ?", (new_hash, new_salt, uid))
        c.execute("DELETE FROM auth_sessions WHERE user_id = ?", (uid,))
        c.execute("INSERT OR REPLACE INTO user_revocations (username, revoked_before) VALUES (?, ?)", (uname, time.time()))
        conn.commit()
        return {"success": True, "username": uname}
    finally:
        conn.close()


def admin_reset_user_quota(username: str) -> Dict[str, Any]:
    uname = str(username or "").strip().lower().lstrip("@")
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT id FROM users WHERE username = ?", (uname,))
        row = c.fetchone()
        if not row:
            return {"success": False, "error": f"User @{uname} not found."}
        uid = int(row["id"])
        c.execute("DELETE FROM chat_quota_events WHERE user_id = ?", (uid,))
        conn.commit()
        return {"success": True, "username": uname}
    finally:
        conn.close()


def admin_set_user_role(username: str, role: str) -> Dict[str, Any]:
    uname = str(username or "").strip().lower().lstrip("@")
    clean_role = "admin" if str(role or "").strip().lower() == "admin" else "user"
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("UPDATE users SET role = ? WHERE username = ?", (clean_role, uname))
        if c.rowcount <= 0:
            return {"success": False, "error": f"User @{uname} not found."}
        conn.commit()
        return {"success": True, "username": uname, "role": clean_role}
    finally:
        conn.close()


def admin_force_logout_user(username: str) -> Dict[str, Any]:
    uname = str(username or "").strip().lower().lstrip("@")
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT id FROM users WHERE username = ?", (uname,))
        row = c.fetchone()
        if not row:
            return {"success": False, "error": f"User @{uname} not found."}
        uid = int(row["id"])
        c.execute("DELETE FROM auth_sessions WHERE user_id = ?", (uid,))
        c.execute("INSERT OR REPLACE INTO user_revocations (username, revoked_before) VALUES (?, ?)", (uname, time.time() + 1.0))
        conn.commit()
        return {"success": True, "username": uname}
    finally:
        conn.close()


# ===================================================================================
# FORTRESS SECURITY: PER-USER ENCRYPTED BYOK VAULT, INTRUSION TELEMETRY & NOTIFICATIONS
# ===================================================================================

_SECURITY_EVENTS_RING: List[Dict[str, Any]] = []

BYOK_PROVIDER_CATALOG: Dict[str, Dict[str, str]] = {
    "gemini": {
        "id": "gemini",
        "name": "Google Gemini (AI Studio)",
        "prefix": "AIza",
        "key_url": "https://aistudio.google.com/apikey",
        "free_tier": "Free tier · Gemini 3 Flash & 2.5 Flash",
        "placeholder": "AIzaSy...",
    },
    "groq": {
        "id": "groq",
        "name": "Groq Cloud (Llama 3.3 70B)",
        "prefix": "gsk_",
        "key_url": "https://console.groq.com/keys",
        "free_tier": "Free tier · Ultra-fast inference",
        "placeholder": "gsk_...",
    },
    "openrouter": {
        "id": "openrouter",
        "name": "OpenRouter (Multi-Model)",
        "prefix": "sk-or-",
        "key_url": "https://openrouter.ai/keys",
        "free_tier": "Free & pay-as-you-go frontier models",
        "placeholder": "sk-or-v1-...",
    },
}

DEFAULT_DAILY_BYOK_NOTIFICATION: Dict[str, Any] = {
    "enabled": True,
    "interval_hours": 24,
    "title": "Connect Your Free Personal API Key",
    "message": (
        "Attach your own free Google Gemini, Groq, or OpenRouter key to unlock dedicated speed "
        "across AURA Brain and Engines 2.0, 2.3, and 2.6 with zero shared traffic limits. "
        "Your key is encrypted per-account inside AURA's zero-trust vault."
    ),
    "updated_at": 0.0,
    "updated_by": "system",
}


def _derive_user_vault_keys(user_id: Any, purpose: str = "byok_v1") -> Tuple[bytes, bytes]:
    master = _get_or_create_secret("AURA_VAULT_SECRET", "vault_secret").encode("utf-8")
    scope = f"aura-fortress:{purpose}:uid={str(user_id)}".encode("utf-8")
    enc_key = hmac.new(master, scope + b":enc", hashlib.sha256).digest()
    mac_key = hmac.new(master, scope + b":mac", hashlib.sha256).digest()
    return enc_key, mac_key


def _ctr_keystream(enc_key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hmac.new(enc_key, nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def encrypt_user_secret(user_id: Any, plaintext: str, purpose: str = "byok_v1") -> str:
    """Encrypt-then-MAC authenticated encryption for per-user secrets (never plaintext at rest)."""
    raw = str(plaintext or "").strip()
    if not raw:
        return ""
    enc_key, mac_key = _derive_user_vault_keys(user_id, purpose=purpose)
    nonce = secrets.token_bytes(16)
    pt = raw.encode("utf-8")
    ks = _ctr_keystream(enc_key, nonce, len(pt))
    ct = bytes(a ^ b for a, b in zip(pt, ks))
    mac = hmac.new(mac_key, b"encv1:" + nonce + ct, hashlib.sha256).digest()
    n_b64 = base64.urlsafe_b64encode(nonce).decode("ascii").rstrip("=")
    c_b64 = base64.urlsafe_b64encode(ct).decode("ascii").rstrip("=")
    m_b64 = base64.urlsafe_b64encode(mac).decode("ascii").rstrip("=")
    return f"encv1:{n_b64}:{c_b64}:{m_b64}"


def decrypt_user_secret(user_id: Any, ciphertext: str, purpose: str = "byok_v1") -> str:
    """Verifies HMAC integrity and decrypts per-user secret; returns '' if tampered or invalid."""
    raw = str(ciphertext or "").strip()
    if not raw or not raw.startswith("encv1:"):
        return ""
    parts = raw.split(":")
    if len(parts) != 4:
        return ""
    _, n_b64, c_b64, m_b64 = parts
    try:
        nonce = base64.urlsafe_b64decode(n_b64 + "=" * ((4 - len(n_b64) % 4) % 4))
        ct = base64.urlsafe_b64decode(c_b64 + "=" * ((4 - len(c_b64) % 4) % 4))
        mac = base64.urlsafe_b64decode(m_b64 + "=" * ((4 - len(m_b64) % 4) % 4))
        enc_key, mac_key = _derive_user_vault_keys(user_id, purpose=purpose)
        expected_mac = hmac.new(mac_key, b"encv1:" + nonce + ct, hashlib.sha256).digest()
        if not hmac.compare_digest(expected_mac, mac):
            return ""
        ks = _ctr_keystream(enc_key, nonce, len(ct))
        pt = bytes(a ^ b for a, b in zip(ct, ks))
        return pt.decode("utf-8")
    except Exception:
        return ""


def mask_api_key(key: str) -> str:
    clean = str(key or "").strip()
    if not clean:
        return ""
    if len(clean) <= 10:
        return clean[:2] + "****"
    return f"{clean[:4]}...{clean[-4:]}"


def detect_api_key_provider(raw_key: str) -> Optional[str]:
    clean = str(raw_key or "").strip()
    if clean.startswith("AIza") and len(clean) >= 25:
        return "gemini"
    if clean.startswith("gsk_") and len(clean) >= 24:
        return "groq"
    if clean.startswith("sk-or-") and len(clean) >= 24:
        return "openrouter"
    return None


def encrypt_byok_envelope(user_id: Any, username: str, keys_map: Dict[str, str], preferred_provider: str = "auto") -> str:
    """Produces a tamper-proof encrypted envelope so personal keys survive serverless cold starts."""
    clean_keys = {
        p: str(v).strip()
        for p, v in (keys_map or {}).items()
        if p in BYOK_PROVIDER_CATALOG and str(v or "").strip()
    }
    if not clean_keys:
        return ""
    payload = json.dumps({
        "u": str(username or "").strip().lower(),
        "keys": clean_keys,
        "pref": str(preferred_provider or "auto").strip().lower(),
        "iat": int(time.time()),
    }, separators=(",", ":"), sort_keys=True)
    return encrypt_user_secret(f"env:{str(username or '').strip().lower()}", payload, purpose="byok_env_v1")


def decrypt_byok_envelope(username: str, envelope: str) -> Dict[str, Any]:
    uname = str(username or "").strip().lower()
    if not uname or not envelope:
        return {}
    raw = decrypt_user_secret(f"env:{uname}", str(envelope).strip(), purpose="byok_env_v1")
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        if not isinstance(parsed, dict) or str(parsed.get("u", "")).lower() != uname:
            return {}
        keys = parsed.get("keys")
        if not isinstance(keys, dict):
            return {}
        return {
            "keys": {k: str(v).strip() for k, v in keys.items() if k in BYOK_PROVIDER_CATALOG and str(v or "").strip()},
            "preferred_provider": str(parsed.get("pref") or "auto").strip().lower(),
        }
    except Exception:
        return {}


def extract_user_byok_keys(user: Optional[Dict[str, Any]], envelope_header: str = "") -> Dict[str, Any]:
    """Decrypts user's personal provider keys from DB settings, falling back to verified envelope."""
    result: Dict[str, str] = {}
    pref = "auto"
    if not isinstance(user, dict):
        return {"keys": result, "preferred_provider": pref}
    uid = user.get("id")
    uname = str(user.get("username") or "").strip().lower()
    settings = user.get("settings") if isinstance(user.get("settings"), dict) else {}
    byok_enc = settings.get("byok_encrypted") if isinstance(settings.get("byok_encrypted"), dict) else {}
    byok_meta = settings.get("byok_meta") if isinstance(settings.get("byok_meta"), dict) else {}
    pref = str(byok_meta.get("preferred_provider") or "auto").strip().lower()

    for prov in BYOK_PROVIDER_CATALOG:
        ct = str(byok_enc.get(prov) or "").strip()
        if ct:
            dec = decrypt_user_secret(uid, ct, purpose="byok_v1")
            if not dec and uname:
                dec = decrypt_user_secret(f"u:{uname}", ct, purpose="byok_v1")
            if dec:
                result[prov] = dec

    # Migrate legacy plaintext brain_settings.api_key seamlessly if present
    legacy_key = str((settings.get("brain_settings") or {}).get("api_key") or "").strip()
    if legacy_key and "gemini" not in result:
        det = detect_api_key_provider(legacy_key) or "gemini"
        result[det] = legacy_key

    # Fallback / re-hydrate from verified encrypted client envelope (survives Vercel /tmp cold starts)
    if envelope_header and uname:
        env_data = decrypt_byok_envelope(uname, envelope_header)
        env_keys = env_data.get("keys") if isinstance(env_data.get("keys"), dict) else {}
        for prov, k_val in env_keys.items():
            if prov not in result and k_val:
                result[prov] = k_val
        if pref == "auto" and env_data.get("preferred_provider"):
            pref = str(env_data["preferred_provider"])

    return {"keys": result, "preferred_provider": pref}


def record_security_event(
    event_type: str,
    severity: str = "warn",
    ip: str = "",
    username: str = "",
    detail: str = "",
) -> None:
    """Records intrusion attempts, auth lockouts, and blocked exploits for the Admin Fortress Shield."""
    evt = {
        "event_type": str(event_type or "unknown")[:64],
        "severity": str(severity or "warn").lower()[:16],
        "ip": str(ip or "")[:64],
        "username": str(username or "")[:64],
        "detail": str(detail or "")[:280],
        "created_at": time.time(),
    }
    _SECURITY_EVENTS_RING.append(evt)
    if len(_SECURITY_EVENTS_RING) > 150:
        del _SECURITY_EVENTS_RING[:-150]
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute(
            "INSERT INTO security_events (event_type, severity, ip, username, detail, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (evt["event_type"], evt["severity"], evt["ip"], evt["username"], evt["detail"], evt["created_at"]),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


def list_security_events(limit: int = 80) -> List[Dict[str, Any]]:
    lim = max(1, min(200, int(limit or 80)))
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute(
            "SELECT id, event_type, severity, ip, username, detail, created_at FROM security_events ORDER BY created_at DESC LIMIT ?",
            (lim,),
        )
        rows = [dict(r) for r in c.fetchall()]
        conn.close()
        if rows:
            return rows
    except Exception:
        pass
    return list(reversed(_SECURITY_EVENTS_RING[-lim:]))


def get_daily_byok_notification_config() -> Dict[str, Any]:
    saved = get_system_config("daily_byok_notification", {})
    merged = dict(DEFAULT_DAILY_BYOK_NOTIFICATION)
    if isinstance(saved, dict):
        merged.update({k: v for k, v in saved.items() if v is not None})
    merged["providers"] = list(BYOK_PROVIDER_CATALOG.values())
    return merged


def save_daily_byok_notification_config(cfg: Dict[str, Any], updated_by: str = "ig.ahmed.irl") -> Dict[str, Any]:
    cur = get_daily_byok_notification_config()
    cur.pop("providers", None)
    if "enabled" in cfg:
        cur["enabled"] = bool(cfg["enabled"])
    if "interval_hours" in cfg:
        try:
            cur["interval_hours"] = max(1, min(168, int(cfg["interval_hours"])))
        except (TypeError, ValueError):
            pass
    if "title" in cfg and str(cfg["title"]).strip():
        cur["title"] = str(cfg["title"]).strip()[:140]
    if "message" in cfg and str(cfg["message"]).strip():
        cur["message"] = str(cfg["message"]).strip()[:500]
    cur["updated_at"] = time.time()
    cur["updated_by"] = str(updated_by or "ig.ahmed.irl")[:64]
    set_system_config("daily_byok_notification", cur)
    out = dict(cur)
    out["providers"] = list(BYOK_PROVIDER_CATALOG.values())
    return out


def list_admin_notifications(limit: int = 20) -> List[Dict[str, Any]]:
    raw = get_system_config("admin_notifications", {"items": []})
    items = raw.get("items") if isinstance(raw, dict) and isinstance(raw.get("items"), list) else []
    return items[: max(1, min(50, int(limit or 20)))]


def push_admin_notification(
    title: str,
    message: str,
    level: str = "info",
    cta_label: str = "",
    cta_url: str = "",
    created_by: str = "ig.ahmed.irl",
) -> Dict[str, Any]:
    clean_title = str(title or "").strip()[:140]
    clean_msg = str(message or "").strip()[:500]
    if not clean_title or not clean_msg:
        return {"success": False, "error": "Notification title and message are required."}
    clean_level = str(level or "info").strip().lower()
    if clean_level not in ("info", "gold", "warn", "critical", "security"):
        clean_level = "info"
    safe_url = str(cta_url or "").strip()[:300]
    if safe_url and not (safe_url.startswith("https://") or safe_url.startswith("http://") or safe_url.startswith("/")):
        safe_url = ""
    item = {
        "id": f"ntf_{secrets.token_hex(6)}",
        "title": clean_title,
        "message": clean_msg,
        "level": clean_level,
        "cta_label": str(cta_label or "").strip()[:48],
        "cta_url": safe_url,
        "created_by": str(created_by or "ig.ahmed.irl")[:64],
        "created_at": time.time(),
    }
    items = list_admin_notifications(limit=30)
    items.insert(0, item)
    set_system_config("admin_notifications", {"items": items[:25]})
    return {"success": True, "notification": item, "items": items[:25]}


def delete_admin_notification(notif_id: str) -> Dict[str, Any]:
    nid = str(notif_id or "").strip()
    items = [it for it in list_admin_notifications(limit=30) if str(it.get("id")) != nid]
    set_system_config("admin_notifications", {"items": items})
    return {"success": True, "items": items}


def get_byok_adoption_stats() -> Dict[str, Any]:
    total = 0
    connected = 0
    provider_counts = {"gemini": 0, "groq": 0, "openrouter": 0}
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT id, settings_json FROM users")
        for row in c.fetchall():
            total += 1
            try:
                st = json.loads(row["settings_json"] or "{}") if isinstance(row, dict) else json.loads(row[1] or "{}")
            except Exception:
                st = {}
            byok = st.get("byok_encrypted") if isinstance(st, dict) else {}
            if isinstance(byok, dict):
                has_any = False
                for p in provider_counts:
                    if str(byok.get(p) or "").strip():
                        provider_counts[p] += 1
                        has_any = True
                if has_any:
                    connected += 1
        conn.close()
    except Exception:
        pass
    pct = round((connected / total) * 100.0, 1) if total > 0 else 0.0
    return {
        "total_users": total,
        "users_with_personal_keys": connected,
        "adoption_percent": pct,
        "provider_counts": provider_counts,
    }


# ---------------------------------------------------------------------------
# V40–V44 LAUNCH SUITE: USER PROFILE, COMPUTE-WEIGHTED SHARED CREDITS & ADMIN CHAT
# ---------------------------------------------------------------------------
BYOK_FREE_TRIAL_DAYS = 3
BYOK_FREE_TRIAL_SECONDS = BYOK_FREE_TRIAL_DAYS * 24 * 60 * 60
BYOK_TRIAL_SHARED_DAILY_CAP = 15
SHARED_CREDIT_POOL_FREE = 100
SHARED_CREDIT_DAILY_FREE = 35
SHARED_CREDIT_POOL_BY_RANK = {
    0: SHARED_CREDIT_POOL_FREE,
    1: SHARED_CREDIT_POOL_FREE,
    2: SHARED_CREDIT_POOL_FREE,
    3: 350,   # AURA Plus without personal key
    4: 700,   # AURA Pro without personal key
    5: 1500,  # AURA Ultra without personal key
}
SHARED_CREDIT_DAILY_BY_RANK = {
    0: SHARED_CREDIT_DAILY_FREE,
    1: SHARED_CREDIT_DAILY_FREE,
    2: SHARED_CREDIT_DAILY_FREE,
    3: 120,
    4: 240,
    5: 500,
}
SHARED_IP_DAILY_CREDIT_CAP = 140  # Anti-secret-multi-account IP guard per UTC day (Owner exempt)
_SHARED_IP_LEDGER_LOCK = threading.Lock()
_SHARED_IP_DAILY_LEDGER: Dict[str, Dict[str, Any]] = {}
ALLOWED_THEMES = ("obsidian", "white", "blue", "graphite", "emerald", "champagne", "rose", "plum", "indigo", "sunset")

_HEAVY_TASK_KEYWORDS = (
    "build a ", "create a ", "full stack", "fullstack", "full app", "complete app",
    "write a complete", "write code", "refactor", "debug this", "architecture",
    "system design", "database schema", "game engine", "website", "landing page",
    "unit tests", "test suite", "algorithm", "essay", "research report",
    "business plan", "comprehensive", "step by step guide", "full project",
    "bana de", "pura code", "poora code", "poora app", "pura app", "website bana",
)


def _utc_day_key(now_ts: Optional[float] = None) -> str:
    ts = float(now_ts if now_ts is not None else time.time())
    return datetime.datetime.fromtimestamp(ts, tz=datetime.timezone.utc).strftime("%Y-%m-%d")


def _is_loopback_ip(ip: str) -> bool:
    s = str(ip or "").strip().lower()
    return s in ("", "127.0.0.1", "::1", "localhost")


def reset_shared_ip_credit_ledger() -> None:
    """Test helper to clear the in-memory per-IP anti-abuse ledger."""
    with _SHARED_IP_LEDGER_LOCK:
        _SHARED_IP_DAILY_LEDGER.clear()


def estimate_task_credit_cost(
    prompt: str,
    *,
    model_tier: str = "",
    web_search: bool = False,
    council_mode: bool = False,
    arena_mode: bool = False,
    swarm_mode: bool = False,
    attachments_count: int = 0,
    plugin_used: bool = False,
) -> Dict[str, Any]:
    """
    Calculates dynamic compute-weighted shared credit cost (1..25 credits):
    Bigger / heavier questions & modes consume proportionally more shared quota.
    """
    txt = str(prompt or "").strip()
    low = txt.lower()
    char_len = len(txt)
    has_code_block = ("```" in txt) or (txt.count("\n") >= 6)
    has_heavy_kw = any(k in low for k in _HEAVY_TASK_KEYWORDS)

    breakdown: List[str] = []
    if char_len > 650 or has_code_block or has_heavy_kw:
        base = 6
        tier_label = "Heavy Work"
    elif char_len > 260:
        base = 4
        tier_label = "Deep Q"
    elif char_len > 70:
        base = 2
        tier_label = "Standard Q"
    else:
        base = 1
        tier_label = "Quick Q"
    breakdown.append(f"{tier_label}:{base}")

    cost = base
    att_n = max(0, int(attachments_count or 0))
    if att_n > 0:
        att_cost = min(6, att_n * 2)
        cost += att_cost
        breakdown.append(f"Attachments:+{att_cost}")
    if web_search:
        cost += 3
        breakdown.append("Web:+3")
    if plugin_used:
        cost += 2
        breakdown.append("Plugin:+2")
    if council_mode:
        cost += 5
        breakdown.append("Council:+5")
    if arena_mode:
        cost += 6
        breakdown.append("Arena2x:+6")
    if swarm_mode:
        cost += 10
        breakdown.append("Swarm4x:+10")
    if str(model_tier or "").strip().lower() in ("aura-2.6", "flagship", "ultra"):
        cost += 2
        breakdown.append("AURA2.6:+2")

    cost = max(1, min(25, int(cost)))
    if cost >= 12:
        tier_label = "Flagship Compute"
    elif cost >= 6:
        tier_label = "Heavy Work"
    return {"cost": cost, "tier_label": tier_label, "breakdown": breakdown}


def _read_shared_credit_state(
    user: Optional[Dict[str, Any]],
    *,
    membership: Optional[Dict[str, Any]] = None,
    has_personal_key: bool = False,
    now_ts: Optional[float] = None,
) -> Dict[str, Any]:
    now = float(now_ts if now_ts is not None else time.time())
    uname = str((user or {}).get("username") or "").strip().lower()
    rank = int((membership or {}).get("rank") or 0)
    is_owner = (uname == "ig.ahmed.irl") or bool((membership or {}).get("is_owner_auto"))
    unlimited = bool(is_owner or has_personal_key)

    total_limit = int(SHARED_CREDIT_POOL_BY_RANK.get(rank, SHARED_CREDIT_POOL_FREE))
    daily_cap = int(SHARED_CREDIT_DAILY_BY_RANK.get(rank, SHARED_CREDIT_DAILY_FREE))
    day_key = _utc_day_key(now)

    settings = (user or {}).get("settings") if isinstance((user or {}).get("settings"), dict) else {}
    sc = settings.get("shared_credits") if isinstance(settings.get("shared_credits"), dict) else {}
    used_total = max(0, int(sc.get("used_total") or 0))
    daily_used = max(0, int(sc.get("daily_used") or 0)) if str(sc.get("day_key") or "") == day_key else 0
    last_cost = max(0, int(sc.get("last_cost") or 0))
    last_tier = str(sc.get("last_tier") or "")

    remaining_total = max(0, total_limit - used_total)
    remaining_daily = max(0, daily_cap - daily_used)
    return {
        "unlimited": unlimited,
        "unlimited_reason": "owner" if is_owner else ("personal_key" if has_personal_key else ""),
        "total_limit": total_limit,
        "used_total": used_total,
        "remaining": None if unlimited else remaining_total,
        "daily_cap": daily_cap,
        "daily_used": daily_used,
        "daily_remaining": None if unlimited else remaining_daily,
        "day_key": day_key,
        "last_cost": last_cost,
        "last_tier": last_tier,
        "exhausted": (not unlimited) and (remaining_total <= 0),
        "daily_exhausted": (not unlimited) and (remaining_daily <= 0),
    }


def _parse_created_timestamp(val: Any) -> float:
    if val is None or val == "":
        return time.time()
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    try:
        return float(s)
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            dt = datetime.datetime.strptime(s[:19], fmt).replace(tzinfo=datetime.timezone.utc)
            return dt.timestamp()
        except ValueError:
            continue
    return time.time()


def get_user_profile(user: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not isinstance(user, dict):
        return {
            "display_name": "",
            "email": "",
            "email_updates_opt_in": True,
            "age": None,
            "dob": "",
            "bio": "",
            "highlights": [],
            "theme": "obsidian",
            "onboarding_completed": False,
        }
    settings = user.get("settings") if isinstance(user.get("settings"), dict) else {}
    prof = settings.get("profile") if isinstance(settings.get("profile"), dict) else {}
    theme = str(prof.get("theme") or "obsidian").strip().lower()
    if theme not in ALLOWED_THEMES:
        theme = "obsidian"
    raw_hl = prof.get("highlights") if isinstance(prof.get("highlights"), list) else []
    clean_hl = [str(x).strip()[:28] for x in raw_hl if str(x).strip()][:4]
    raw_soc = prof.get("socials") if isinstance(prof.get("socials"), dict) else {}
    clean_soc = {
        k: str(raw_soc.get(k) or "").strip()[:120]
        for k in ("github", "website", "x", "linkedin")
    }
    return {
        "display_name": str(prof.get("display_name") or "").strip()[:48],
        "email": str(prof.get("email") or "").strip()[:120],
        "email_updates_opt_in": bool(prof.get("email_updates_opt_in", True)),
        "age": prof.get("age") if isinstance(prof.get("age"), int) else None,
        "dob": str(prof.get("dob") or "").strip()[:16],
        "bio": str(prof.get("bio") or "").strip()[:160],
        "headline": str(prof.get("headline") or "").strip()[:90],
        "location": str(prof.get("location") or "").strip()[:60],
        "banner": str(prof.get("banner") or "obsidian").strip()[:24],
        "avatar_emoji": str(prof.get("avatar_emoji") or "").strip()[:8],
        "avatar_bg": str(prof.get("avatar_bg") or "#1a2030").strip()[:24],
        "avatar_url": str(prof.get("avatar_url") or "").strip()[:260000],
        "socials": clean_soc,
        "public_card": bool(prof.get("public_card", True)),
        "highlights": clean_hl,
        "theme": theme,
        "onboarding_completed": bool(prof.get("onboarding_completed", False)),
    }


def update_user_profile(user: Dict[str, Any], updates: Dict[str, Any]) -> Dict[str, Any]:
    cur = get_user_profile(user)
    if "display_name" in updates:
        cur["display_name"] = str(updates.get("display_name") or "").strip()[:48]
    if "email" in updates:
        em = str(updates.get("email") or "").strip().lower()[:120]
        if em and ("@" not in em or "." not in em.split("@")[-1]):
            return {"success": False, "error": "Please enter a valid email address."}
        cur["email"] = em
    if "email_updates_opt_in" in updates:
        cur["email_updates_opt_in"] = bool(updates.get("email_updates_opt_in"))
    if "age" in updates:
        raw_age = updates.get("age")
        if raw_age is None or str(raw_age).strip() == "":
            cur["age"] = None
        else:
            try:
                ai = int(raw_age)
                if 7 <= ai <= 120:
                    cur["age"] = ai
                else:
                    return {"success": False, "error": "Age must be between 7 and 120."}
            except (TypeError, ValueError):
                return {"success": False, "error": "Age must be a number."}
    if "dob" in updates:
        dob_s = str(updates.get("dob") or "").strip()[:16]
        if dob_s and len(dob_s) == 10 and dob_s[4] == "-" and dob_s[7] == "-":
            cur["dob"] = dob_s
        elif not dob_s:
            cur["dob"] = ""
    if "bio" in updates:
        cur["bio"] = str(updates.get("bio") or "").strip()[:160]
    if "headline" in updates:
        cur["headline"] = str(updates.get("headline") or "").strip()[:90]
    if "location" in updates:
        cur["location"] = str(updates.get("location") or "").strip()[:60]
    if "banner" in updates:
        cur["banner"] = str(updates.get("banner") or "obsidian").strip()[:24]
    if "avatar_emoji" in updates:
        cur["avatar_emoji"] = str(updates.get("avatar_emoji") or "").strip()[:8]
    if "avatar_bg" in updates:
        cur["avatar_bg"] = str(updates.get("avatar_bg") or "#1a2030").strip()[:24]
    if "avatar_url" in updates:
        av = str(updates.get("avatar_url") or "").strip()
        if not av or av == "/founder_ahmed.jpg" or (av.startswith("data:image/") and len(av) <= 260000):
            cur["avatar_url"] = av
    if "socials" in updates and isinstance(updates.get("socials"), dict):
        cur["socials"] = {
            k: str(updates["socials"].get(k) or "").strip()[:120]
            for k in ("github", "website", "x", "linkedin")
        }
    if "public_card" in updates:
        cur["public_card"] = bool(updates.get("public_card"))
    if "highlights" in updates and isinstance(updates.get("highlights"), list):
        cur["highlights"] = [str(x).strip()[:28] for x in updates["highlights"] if str(x).strip()][:4]
    if "theme" in updates:
        th = str(updates.get("theme") or "obsidian").strip().lower()
        if th in ALLOWED_THEMES:
            cur["theme"] = th
    if "onboarding_completed" in updates:
        cur["onboarding_completed"] = bool(updates.get("onboarding_completed"))

    settings = dict(user.get("settings") or {})
    settings["profile"] = cur
    if "trial_started_at" not in settings:
        settings["trial_started_at"] = _parse_created_timestamp(user.get("created_at"))
    user["settings"] = settings
    if user.get("id") is not None:
        save_user_settings(int(user["id"]), settings)
    return {"success": True, "profile": cur}


def evaluate_byok_trial_status(
    user: Optional[Dict[str, Any]],
    membership: Optional[Dict[str, Any]] = None,
    has_personal_key: bool = False,
    now_ts: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Enforces BOTH the 5-day shared-key free trial AND the compute-weighted shared
    credit pool strictly per user (server-side only):
    - Owner (@ig.ahmed.irl) and users who connected their own free Google AI Studio /
      Groq / OpenRouter personal key are 100% UNLIMITED and NEVER locked.
    - Free users without a personal key get 5 days (120h) AND 100 weighted shared
      credits (35/day max) — bigger questions/tasks consume more credits; whichever
      limit runs out first locks ONLY that user until they attach their own $0 key.
    - Paid users without a personal key are never time-locked, but still have a
      generous anti-abuse shared ceiling (Plus 350 / Pro 700 / Ultra 1500) so no
      automated script can secretly drain the owner's shared key.
    """
    now = float(now_ts if now_ts is not None else time.time())
    uname = str((user or {}).get("username") or "").strip().lower()
    rank = int((membership or {}).get("rank") or 0)
    is_owner = (uname == "ig.ahmed.irl") or bool((membership or {}).get("is_owner_auto"))
    is_paid = rank >= 3

    settings = (user or {}).get("settings") if isinstance((user or {}).get("settings"), dict) else {}
    started_at = settings.get("trial_started_at")
    if started_at is None:
        started_at = _parse_created_timestamp((user or {}).get("created_at"))
    else:
        started_at = _parse_created_timestamp(started_at)

    expires_at = started_at + BYOK_FREE_TRIAL_SECONDS
    remaining_sec = max(0.0, expires_at - now)
    days_left = int((remaining_sec + 86399) // 86400) if remaining_sec > 0 else 0
    hours_left = int((remaining_sec + 3599) // 3600) if remaining_sec > 0 else 0

    credits = _read_shared_credit_state(
        user,
        membership=membership,
        has_personal_key=has_personal_key,
        now_ts=now,
    )
    time_exempt = bool(is_owner or is_paid or has_personal_key)
    credit_exempt = bool(is_owner or has_personal_key)
    time_locked = (not time_exempt) and (remaining_sec <= 0)
    credit_locked = (not credit_exempt) and bool(credits.get("exhausted"))
    locked = bool(time_locked or credit_locked)
    lock_reason = (
        "byok_trial_expired" if time_locked
        else ("byok_quota_exhausted" if credit_locked else "")
    )
    return {
        "trial_days": BYOK_FREE_TRIAL_DAYS,
        "started_at": started_at,
        "expires_at": expires_at,
        "remaining_seconds": int(remaining_sec),
        "days_left": days_left,
        "hours_left": hours_left,
        "has_personal_key": bool(has_personal_key),
        "exempt": bool(is_owner or has_personal_key),
        "time_exempt": time_exempt,
        "exempt_reason": "owner" if is_owner else ("personal_key" if has_personal_key else ("paid_plan" if is_paid else "")),
        "locked": locked,
        "lock_reason": lock_reason,
        "shared_daily_cap": BYOK_TRIAL_SHARED_DAILY_CAP,
        "credits": credits,
        "google_ai_studio_url": "https://aistudio.google.com/app/apikey",
        "groq_console_url": "https://console.groq.com/keys",
    }


def consume_shared_credits(
    user: Optional[Dict[str, Any]],
    cost: int,
    *,
    client_ip: str = "",
    membership: Optional[Dict[str, Any]] = None,
    has_personal_key: bool = False,
    tier_label: str = "",
    enforce_precheck: bool = True,
    now_ts: Optional[float] = None,
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Atomically verifies & deducts weighted shared-key compute credits.
    Returns (allowed, error_code, updated_trial_status).
    - Owner (@ig.ahmed.irl) and personal-BYOK users ALWAYS pass with 0 deduction.
    - Enforces total pool, daily cap, 5-day window, and per-IP anti-multi-account cap.
    """
    now = float(now_ts if now_ts is not None else time.time())
    trial = evaluate_byok_trial_status(
        user,
        membership=membership,
        has_personal_key=has_personal_key,
        now_ts=now,
    )
    credits = trial["credits"]
    if credits.get("unlimited"):
        return True, "", trial

    spend = max(1, int(cost or 1))
    if enforce_precheck:
        if trial.get("locked"):
            return False, str(trial.get("lock_reason") or "byok_trial_expired"), trial
        if int(credits.get("remaining") or 0) <= 0:
            return False, "byok_quota_exhausted", trial
        if int(credits.get("daily_remaining") or 0) <= 0:
            return False, "byok_daily_credits_exhausted", trial

        # Anti-secret-multi-account IP guard (real external IPs only; Owner already returned above)
        ip_clean = str(client_ip or "").strip()
        day_key = credits["day_key"]
        if not _is_loopback_ip(ip_clean):
            with _SHARED_IP_LEDGER_LOCK:
                entry = _SHARED_IP_DAILY_LEDGER.get(ip_clean)
                if not entry or entry.get("day") != day_key:
                    entry = {"day": day_key, "used": 0, "users": set()}
                    _SHARED_IP_DAILY_LEDGER[ip_clean] = entry
                if int(entry["used"]) >= SHARED_IP_DAILY_CREDIT_CAP:
                    return False, "byok_ip_abuse_guard", trial

    # Deduct credits from user's persistent settings
    if isinstance(user, dict):
        settings = dict(user.get("settings") or {})
        sc = dict(settings.get("shared_credits") or {}) if isinstance(settings.get("shared_credits"), dict) else {}
        day_key = credits["day_key"]
        prev_day = str(sc.get("day_key") or "")
        prev_daily = max(0, int(sc.get("daily_used") or 0)) if prev_day == day_key else 0
        sc["used_total"] = max(0, int(sc.get("used_total") or 0)) + spend
        sc["daily_used"] = prev_daily + spend
        sc["day_key"] = day_key
        sc["last_cost"] = spend
        sc["last_tier"] = str(tier_label or sc.get("last_tier") or "Standard Q")[:40]
        sc["updated_at"] = int(now)
        settings["shared_credits"] = sc
        if "trial_started_at" not in settings:
            settings["trial_started_at"] = _parse_created_timestamp(user.get("created_at"))
        user["settings"] = settings
        if user.get("id") is not None:
            try:
                save_user_settings(int(user["id"]), settings)
            except (TypeError, ValueError):
                pass

    # Record IP usage for non-loopback requests
    ip_clean = str(client_ip or "").strip()
    if not _is_loopback_ip(ip_clean):
        day_key = credits["day_key"]
        with _SHARED_IP_LEDGER_LOCK:
            entry = _SHARED_IP_DAILY_LEDGER.get(ip_clean)
            if not entry or entry.get("day") != day_key:
                entry = {"day": day_key, "used": 0, "users": set()}
                _SHARED_IP_DAILY_LEDGER[ip_clean] = entry
            entry["used"] = int(entry["used"]) + spend
            uname = str((user or {}).get("username") or "").strip().lower()
            if uname:
                entry["users"].add(uname)

    updated = evaluate_byok_trial_status(
        user,
        membership=membership,
        has_personal_key=has_personal_key,
        now_ts=now,
    )
    return True, "", updated


def record_shared_output_surcharge(
    user: Optional[Dict[str, Any]],
    reply_text: str,
    *,
    client_ip: str = "",
    membership: Optional[Dict[str, Any]] = None,
    has_personal_key: bool = False,
) -> Dict[str, Any]:
    """
    Applies post-generation output-size surcharge when the AI produces massive
    multi-file / long-form code on the shared key pool (>2200 chars: +2, >4500 chars: +4).
    Never blocks the already-completed reply; accurately updates balance for the next turn.
    """
    n_chars = len(str(reply_text or ""))
    extra = 4 if n_chars > 4500 else (2 if n_chars > 2200 else 0)
    if extra <= 0:
        return evaluate_byok_trial_status(user, membership=membership, has_personal_key=has_personal_key)
    _, _, updated = consume_shared_credits(
        user,
        extra,
        client_ip=client_ip,
        membership=membership,
        has_personal_key=has_personal_key,
        tier_label="Large Output",
        enforce_precheck=False,
    )
    return updated


def send_admin_chat_message(username: str, sender: str, message: str) -> Dict[str, Any]:
    uname = str(username or "").strip().lower()[:64]
    snd = "admin" if str(sender or "").strip().lower() == "admin" else "user"
    txt = str(message or "").strip()[:2000]
    if not uname or not txt:
        return {"success": False, "error": "Username and message text are required."}
    now = time.time()
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO admin_support_chats (username, sender, message, is_read, created_at) VALUES (?, ?, ?, 0, ?)",
        (uname, snd, txt, now),
    )
    msg_id = c.lastrowid
    conn.commit()
    conn.close()
    return {
        "success": True,
        "item": {
            "id": msg_id,
            "username": uname,
            "sender": snd,
            "message": txt,
            "is_read": False,
            "created_at": now,
        },
    }


def get_admin_chat_messages(
    username: str,
    limit: int = 100,
    mark_read_sender: Optional[str] = None,
) -> List[Dict[str, Any]]:
    uname = str(username or "").strip().lower()[:64]
    if not uname:
        return []
    lim = max(1, min(200, int(limit or 100)))
    conn = get_connection()
    c = conn.cursor()
    if mark_read_sender in ("user", "admin"):
        c.execute(
            "UPDATE admin_support_chats SET is_read = 1 WHERE username = ? AND sender = ? AND is_read = 0",
            (uname, mark_read_sender),
        )
        conn.commit()
    c.execute(
        "SELECT id, username, sender, message, is_read, created_at FROM admin_support_chats WHERE username = ? ORDER BY created_at ASC LIMIT ?",
        (uname, lim),
    )
    rows = [
        {
            "id": r["id"] if isinstance(r, dict) else r[0],
            "username": r["username"] if isinstance(r, dict) else r[1],
            "sender": r["sender"] if isinstance(r, dict) else r[2],
            "message": r["message"] if isinstance(r, dict) else r[3],
            "is_read": bool(r["is_read"] if isinstance(r, dict) else r[4]),
            "created_at": float(r["created_at"] if isinstance(r, dict) else r[5]),
        }
        for r in c.fetchall()
    ]
    conn.close()
    return rows


def list_admin_chat_threads(limit: int = 80) -> List[Dict[str, Any]]:
    lim = max(1, min(200, int(limit or 80)))
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        """
        SELECT username,
               COUNT(*) AS total_messages,
               SUM(CASE WHEN sender = 'user' AND is_read = 0 THEN 1 ELSE 0 END) AS unread_count,
               MAX(created_at) AS last_at
        FROM admin_support_chats
        GROUP BY username
        ORDER BY last_at DESC
        LIMIT ?
        """,
        (lim,),
    )
    raw_threads = c.fetchall()
    out: List[Dict[str, Any]] = []
    for r in raw_threads:
        uname = r["username"] if isinstance(r, dict) else r[0]
        total_m = int(r["total_messages"] if isinstance(r, dict) else r[1])
        unread = int((r["unread_count"] if isinstance(r, dict) else r[2]) or 0)
        last_at = float((r["last_at"] if isinstance(r, dict) else r[3]) or 0)
        c.execute(
            "SELECT sender, message FROM admin_support_chats WHERE username = ? ORDER BY created_at DESC LIMIT 1",
            (uname,),
        )
        last_row = c.fetchone()
        last_sender = (last_row["sender"] if isinstance(last_row, dict) else last_row[0]) if last_row else "user"
        last_msg = (last_row["message"] if isinstance(last_row, dict) else last_row[1]) if last_row else ""

        c.execute("SELECT settings_json FROM users WHERE LOWER(username) = LOWER(?) LIMIT 1", (uname,))
        u_row = c.fetchone()
        display_name = ""
        user_email = ""
        if u_row:
            try:
                st = json.loads((u_row["settings_json"] if isinstance(u_row, dict) else u_row[0]) or "{}")
                prof = st.get("profile") if isinstance(st, dict) else {}
                if isinstance(prof, dict):
                    display_name = str(prof.get("display_name") or "")
                    user_email = str(prof.get("email") or "")
            except Exception:
                pass
        out.append({
            "username": uname,
            "display_name": display_name,
            "email": user_email,
            "total_messages": total_m,
            "unread_count": unread,
            "last_at": last_at,
            "last_sender": last_sender,
            "last_message": str(last_msg)[:140],
        })
    conn.close()
    return out
