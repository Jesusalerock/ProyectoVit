import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SQLITE_PATH = os.path.join(PROJECT_ROOT, "data", "qa_users.db")
WORKSPACES_ROOT = os.path.join(PROJECT_ROOT, "user_workspaces")
TEMPLATE_CONFIG_PATH = os.path.join(PROJECT_ROOT, "qa.config.json")

USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,31}$")
PBKDF2_ITERATIONS = 260_000

_DB_STATE = {
    "initialized": False,
    "engine": "sqlite",
    "driver": "sqlite3",
    "detail": "SQLite local",
    "pg_params": None,
    "sqlite_path": DEFAULT_SQLITE_PATH,
}


def _read_dotenv(env_path=None):
    """Lee variables clave=valor desde .env sin requerir python-dotenv."""
    path = env_path or os.path.join(PROJECT_ROOT, ".env")
    values = {}
    if not os.path.exists(path):
        return values
    try:
        with open(path, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip().strip('"').strip("'")
                if key:
                    values[key] = val
    except Exception:
        pass
    return values


def _get_env(key, dotenv_vals, default=""):
    val = os.environ.get(key)
    if val is not None and str(val).strip() != "":
        return str(val).strip()
    return str(dotenv_vals.get(key, default) or default).strip()


def _detect_pg_driver():
    try:
        import psycopg  # type: ignore
        return "psycopg", psycopg
    except ImportError:
        pass
    try:
        import psycopg2  # type: ignore
        return "psycopg2", psycopg2
    except ImportError:
        pass
    return None, None


def _build_pg_params(dotenv_vals):
    dsn = _get_env("QA_DATABASE_URL", dotenv_vals)
    if dsn and dsn.startswith(("postgres://", "postgresql://")):
        return {"dsn": dsn}

    db_conn = _get_env("DB_CONNECTION", dotenv_vals).lower()
    if db_conn in ("pgsql", "postgres", "postgresql"):
        host = _get_env("DB_HOST", dotenv_vals, "127.0.0.1")
        port = _get_env("DB_PORT", dotenv_vals, "5432")
        dbname = _get_env("DB_DATABASE", dotenv_vals, "laravel")
        user = _get_env("DB_USERNAME", dotenv_vals, "postgres")
        password = _get_env("DB_PASSWORD", dotenv_vals, "")
        return {
            "host": host,
            "port": int(port) if port.isdigit() else 5432,
            "dbname": dbname,
            "user": user,
            "password": password,
            "connect_timeout": 4,
        }
    return None


def _open_pg_connection(driver_name, driver_mod, params):
    if "dsn" in params:
        if driver_name == "psycopg":
            return driver_mod.connect(params["dsn"], connect_timeout=4)
        return driver_mod.connect(params["dsn"], connect_timeout=4)
    return driver_mod.connect(**params)


def configure_database(sqlite_path=None, force_reinit=False):
    """
    Inicializa el motor de BD:
    1. Si QA_DATABASE_URL o .env (DB_CONNECTION=pgsql) apunta a PostgreSQL y el driver
       + servidor responden, usa PostgreSQL directamente.
    2. En caso contrario, usa SQLite local (WAL) de forma transparente.
    """
    if _DB_STATE["initialized"] and not force_reinit and sqlite_path is None:
        return _DB_STATE

    target_sqlite = sqlite_path or os.environ.get("QA_USERS_DB_PATH") or DEFAULT_SQLITE_PATH
    _DB_STATE["sqlite_path"] = target_sqlite
    _DB_STATE["pg_params"] = None

    if sqlite_path is None and not os.environ.get("QA_FORCE_SQLITE"):
        dotenv_vals = _read_dotenv()
        pg_params = _build_pg_params(dotenv_vals)
        if pg_params:
            driver_name, driver_mod = _detect_pg_driver()
            if driver_mod is not None:
                try:
                    conn = _open_pg_connection(driver_name, driver_mod, pg_params)
                    conn.close()
                    _DB_STATE["engine"] = "postgresql"
                    _DB_STATE["driver"] = driver_name
                    _DB_STATE["pg_params"] = pg_params
                    db_label = pg_params.get("dbname") or "PostgreSQL"
                    host_label = pg_params.get("host") or "DSN"
                    _DB_STATE["detail"] = f"PostgreSQL ({db_label} @ {host_label})"
                    _init_schema()
                    _DB_STATE["initialized"] = True
                    return _DB_STATE
                except Exception as exc:
                    _DB_STATE["detail"] = f"SQLite local (PostgreSQL no accesible: {type(exc).__name__})"
            else:
                _DB_STATE["detail"] = "SQLite local (instala psycopg2-binary para usar PostgreSQL)"
        else:
            _DB_STATE["detail"] = "SQLite local (configura DB_CONNECTION=pgsql en .env para PostgreSQL)"
    else:
        _DB_STATE["detail"] = "SQLite local"

    _DB_STATE["engine"] = "sqlite"
    _DB_STATE["driver"] = "sqlite3"
    os.makedirs(os.path.dirname(os.path.abspath(target_sqlite)), exist_ok=True)
    _init_schema()
    _DB_STATE["initialized"] = True
    return _DB_STATE


def get_db_status():
    configure_database()
    return {
        "engine": _DB_STATE["engine"],
        "driver": _DB_STATE["driver"],
        "detail": _DB_STATE["detail"],
    }


@contextmanager
def _db_cursor(auto_init=True):
    if auto_init and not _DB_STATE["initialized"]:
        configure_database()

    if _DB_STATE["engine"] == "postgresql":
        driver_name, driver_mod = _detect_pg_driver()
        conn = _open_pg_connection(driver_name, driver_mod, _DB_STATE["pg_params"])
        try:
            cur = conn.cursor()
            yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    else:
        conn = sqlite3.connect(_DB_STATE["sqlite_path"], timeout=10)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            cur = conn.cursor()
            yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def _sql(query):
    if _DB_STATE["engine"] == "postgresql":
        return query.replace("?", "%s")
    return query


def _init_schema():
    is_pg = _DB_STATE["engine"] == "postgresql"
    id_col = "SERIAL PRIMARY KEY" if is_pg else "INTEGER PRIMARY KEY AUTOINCREMENT"
    active_default = "TRUE" if is_pg else "1"
    active_type = "BOOLEAN" if is_pg else "INTEGER"

    ddl_statements = [
        f"""
        CREATE TABLE IF NOT EXISTS qa_users (
            id {id_col},
            username VARCHAR(64) UNIQUE NOT NULL,
            full_name VARCHAR(120) NOT NULL,
            email VARCHAR(160) NOT NULL,
            password_hash TEXT NOT NULL,
            role VARCHAR(20) NOT NULL DEFAULT 'analyst',
            is_active {active_type} NOT NULL DEFAULT {active_default},
            created_at VARCHAR(40) NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS qa_sessions (
            token VARCHAR(128) PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES qa_users(id) ON DELETE CASCADE,
            created_at VARCHAR(40) NOT NULL,
            expires_at VARCHAR(40) NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS qa_user_configs (
            user_id INTEGER PRIMARY KEY REFERENCES qa_users(id) ON DELETE CASCADE,
            config_json TEXT NOT NULL,
            updated_at VARCHAR(40) NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS qa_app_settings (
            setting_key VARCHAR(64) PRIMARY KEY,
            setting_value TEXT NOT NULL,
            updated_at VARCHAR(40) NOT NULL
        )
        """,
    ]
    with _db_cursor(auto_init=False) as cur:
        for stmt in ddl_statements:
            cur.execute(stmt)


# ==============================================================================
# SEGURIDAD DE CONTRASEÑAS Y USUARIOS
# ==============================================================================

def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password, stored_hash):
    try:
        algo, iter_str, salt_hex, digest_hex = str(stored_hash).split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def normalize_username(raw_username):
    return str(raw_username or "").strip().lower()


def _utc_now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def count_users():
    configure_database()
    with _db_cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM qa_users")
        row = cur.fetchone()
        return int(row[0]) if row else 0


def register_user(username, full_name, email, password, role=None):
    """Registra un usuario nuevo. El primer usuario creado recibe rol 'admin'."""
    configure_database()
    clean_user = normalize_username(username)
    clean_name = str(full_name or "").strip()
    clean_email = str(email or "").strip().lower()

    if not USERNAME_RE.match(clean_user):
        return False, "El usuario debe tener entre 3 y 32 caracteres (solo letras minúsculas, números, '.', '_' o '-').", None
    if len(clean_name) < 2:
        return False, "Ingresa tu nombre completo (mínimo 2 caracteres).", None
    if "@" not in clean_email or "." not in clean_email.split("@")[-1]:
        return False, "Ingresa un correo electrónico válido.", None
    if len(str(password or "")) < 6:
        return False, "La contraseña debe tener al menos 6 caracteres.", None

    assigned_role = role if role in ("admin", "analyst") else ("admin" if count_users() == 0 else "analyst")
    pw_hash = hash_password(password)
    now_iso = _utc_now_iso()
    active_val = True if _DB_STATE["engine"] == "postgresql" else 1

    try:
        with _db_cursor() as cur:
            cur.execute(_sql("SELECT id FROM qa_users WHERE username = ?"), (clean_user,))
            if cur.fetchone():
                return False, f"El usuario '{clean_user}' ya está registrado.", None

            cur.execute(
                _sql(
                    "INSERT INTO qa_users (username, full_name, email, password_hash, role, is_active, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)"
                ),
                (clean_user, clean_name, clean_email, pw_hash, assigned_role, active_val, now_iso),
            )
            cur.execute(
                _sql("SELECT id, username, full_name, email, role, is_active FROM qa_users WHERE username = ?"),
                (clean_user,),
            )
            row = cur.fetchone()
    except Exception as exc:
        return False, f"No se pudo registrar el usuario: {exc}", None

    user_dict = _row_to_user(row)
    # Inicializar su espacio aislado y su configuración inicial
    ensure_user_workspace_config(user_dict["id"], user_dict["username"])
    return True, f"Usuario '{clean_user}' creado con rol {assigned_role}.", user_dict


def _row_to_user(row):
    if not row:
        return None
    return {
        "id": int(row[0]),
        "username": str(row[1]),
        "full_name": str(row[2]),
        "email": str(row[3]),
        "role": str(row[4]),
        "is_active": bool(row[5]),
    }


def authenticate_user(username, password):
    configure_database()
    clean_user = normalize_username(username)
    if not clean_user or not password:
        return None, "Ingresa tu usuario y contraseña."

    with _db_cursor() as cur:
        cur.execute(
            _sql("SELECT id, username, full_name, email, role, is_active, password_hash FROM qa_users WHERE username = ?"),
            (clean_user,),
        )
        row = cur.fetchone()

    if not row:
        return None, "Usuario o contraseña incorrectos."
    if not bool(row[5]):
        return None, "Esta cuenta está desactivada. Contacta al administrador."
    if not verify_password(password, row[6]):
        return None, "Usuario o contraseña incorrectos."

    user = _row_to_user(row[:6])
    ensure_user_workspace_config(user["id"], user["username"])
    return user, None


def list_users():
    configure_database()
    with _db_cursor() as cur:
        cur.execute("SELECT id, username, full_name, email, role, is_active, created_at FROM qa_users ORDER BY id ASC")
        rows = cur.fetchall()
    return [
        {
            "id": int(r[0]),
            "username": str(r[1]),
            "full_name": str(r[2]),
            "email": str(r[3]),
            "role": str(r[4]),
            "is_active": bool(r[5]),
            "created_at": str(r[6]),
        }
        for r in rows
    ]


def set_user_active(user_id, active, acting_user_id=None):
    configure_database()
    target_id = int(user_id)
    if acting_user_id is not None and target_id == int(acting_user_id) and not active:
        return False, "No puedes desactivar tu propia cuenta."

    with _db_cursor() as cur:
        cur.execute(_sql("SELECT username, role, is_active FROM qa_users WHERE id = ?"), (target_id,))
        row = cur.fetchone()
        if not row:
            return False, "Usuario no encontrado."
        username, role, was_active = str(row[0]), str(row[1]), bool(row[2])

        if not active and role == "admin" and was_active and count_active_admins() <= 1:
            return False, "No se puede desactivar al único administrador activo del sistema."

        val = bool(active) if _DB_STATE["engine"] == "postgresql" else (1 if active else 0)
        cur.execute(_sql("UPDATE qa_users SET is_active = ? WHERE id = ?"), (val, target_id))
        if not active:
            cur.execute(_sql("DELETE FROM qa_sessions WHERE user_id = ?"), (target_id,))

    estado_txt = "activado" if active else "desactivado y sus sesiones fueron revocadas"
    return True, f"Usuario '@{username}' {estado_txt}."


def count_active_admins():
    configure_database()
    active_val = True if _DB_STATE["engine"] == "postgresql" else 1
    with _db_cursor() as cur:
        cur.execute(
            _sql("SELECT COUNT(*) FROM qa_users WHERE role = 'admin' AND is_active = ?"),
            (active_val,),
        )
        row = cur.fetchone()
        return int(row[0]) if row else 0


def update_user_role(user_id, new_role, acting_user_id=None):
    configure_database()
    target_id = int(user_id)
    clean_role = str(new_role or "").strip().lower()
    if clean_role not in ("admin", "analyst"):
        return False, "Rol inválido. Debe ser 'admin' o 'analyst'."
    if acting_user_id is not None and target_id == int(acting_user_id) and clean_role != "admin":
        return False, "No puedes quitarte a ti mismo el rol de administrador."

    with _db_cursor() as cur:
        cur.execute(_sql("SELECT username, role, is_active FROM qa_users WHERE id = ?"), (target_id,))
        row = cur.fetchone()
        if not row:
            return False, "Usuario no encontrado."
        username, old_role, is_active = str(row[0]), str(row[1]), bool(row[2])

        if old_role == "admin" and clean_role != "admin" and is_active and count_active_admins() <= 1:
            return False, "Debe permanecer al menos un administrador activo en el sistema."

        cur.execute(_sql("UPDATE qa_users SET role = ? WHERE id = ?"), (clean_role, target_id))

    return True, f"Rol de '@{username}' actualizado a '{clean_role}'."


def reset_user_password(user_id, new_password):
    configure_database()
    target_id = int(user_id)
    if len(str(new_password or "")) < 6:
        return False, "La nueva contraseña debe tener al menos 6 caracteres."

    pw_hash = hash_password(new_password)
    with _db_cursor() as cur:
        cur.execute(_sql("SELECT username FROM qa_users WHERE id = ?"), (target_id,))
        row = cur.fetchone()
        if not row:
            return False, "Usuario no encontrado."
        username = str(row[0])
        cur.execute(_sql("UPDATE qa_users SET password_hash = ? WHERE id = ?"), (pw_hash, target_id))
        cur.execute(_sql("DELETE FROM qa_sessions WHERE user_id = ?"), (target_id,))

    return True, f"Contraseña de '@{username}' restablecida y sesiones activas cerradas."


def delete_user(user_id, acting_user_id=None, remove_workspace=True, workspaces_root=None):
    configure_database()
    target_id = int(user_id)
    if acting_user_id is not None and target_id == int(acting_user_id):
        return False, "No puedes eliminar tu propia cuenta."

    with _db_cursor() as cur:
        cur.execute(_sql("SELECT username, role, is_active FROM qa_users WHERE id = ?"), (target_id,))
        row = cur.fetchone()
        if not row:
            return False, "Usuario no encontrado."
        username, role, is_active = str(row[0]), str(row[1]), bool(row[2])

        if role == "admin" and is_active and count_active_admins() <= 1:
            return False, "No se puede eliminar al único administrador activo del sistema."

        cur.execute(_sql("DELETE FROM qa_sessions WHERE user_id = ?"), (target_id,))
        cur.execute(_sql("DELETE FROM qa_user_configs WHERE user_id = ?"), (target_id,))
        cur.execute(_sql("DELETE FROM qa_users WHERE id = ?"), (target_id,))

    if remove_workspace and USERNAME_RE.match(username):
        root = os.path.abspath(workspaces_root or WORKSPACES_ROOT)
        user_dir = os.path.abspath(os.path.join(root, username))
        if user_dir.startswith(root + os.sep) and os.path.isdir(user_dir):
            shutil.rmtree(user_dir, ignore_errors=True)

    return True, f"Usuario '@{username}' eliminado permanentemente."


# ==============================================================================
# AJUSTES GLOBALES DE SEGURIDAD (AUTO-REGISTRO PÚBLICO)
# ==============================================================================

def get_app_setting(key, default=None):
    configure_database()
    with _db_cursor() as cur:
        cur.execute(_sql("SELECT setting_value FROM qa_app_settings WHERE setting_key = ?"), (str(key),))
        row = cur.fetchone()
    return row[0] if row else default


def set_app_setting(key, value):
    configure_database()
    now_iso = _utc_now_iso()
    with _db_cursor() as cur:
        cur.execute(
            _sql(
                "INSERT INTO qa_app_settings (setting_key, setting_value, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value, updated_at = excluded.updated_at"
            ),
            (str(key), str(value), now_iso),
        )


def is_public_registration_allowed():
    """
    Si no existen usuarios aún (primer inicio), siempre permite crear el admin inicial.
    Una vez que existe al menos un usuario, depende del ajuste 'allow_public_registration'
    (por defecto 'false': solo el administrador puede crear cuentas).
    """
    if count_users() == 0:
        return True
    val = get_app_setting("allow_public_registration", "false")
    return str(val).strip().lower() in ("1", "true", "yes", "on")


def set_public_registration(allowed):
    set_app_setting("allow_public_registration", "true" if allowed else "false")


# ==============================================================================
# SESIONES PERSISTENTES (SOBREVIVEN A F5 SIN MEZCLAR COMPUTADORAS)
# ==============================================================================

def create_session(user_id, ttl_hours=24):
    configure_database()
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=ttl_hours)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    exp_iso = expires.strftime("%Y-%m-%dT%H:%M:%SZ")

    with _db_cursor() as cur:
        cur.execute(_sql("DELETE FROM qa_sessions WHERE expires_at < ?"), (now_iso,))
        cur.execute(
            _sql("INSERT INTO qa_sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)"),
            (token, int(user_id), now_iso, exp_iso),
        )
    return token


def validate_session(token):
    if not token or not isinstance(token, str):
        return None
    configure_database()
    now_iso = _utc_now_iso()

    with _db_cursor() as cur:
        cur.execute(
            _sql(
                "SELECT u.id, u.username, u.full_name, u.email, u.role, u.is_active, s.expires_at "
                "FROM qa_sessions s "
                "JOIN qa_users u ON u.id = s.user_id "
                "WHERE s.token = ?"
            ),
            (token.strip(),),
        )
        row = cur.fetchone()

    if not row:
        return None
    if str(row[6]) < now_iso or not bool(row[5]):
        revoke_session(token)
        return None

    user = _row_to_user(row[:6])
    ensure_user_workspace_config(user["id"], user["username"])
    return user


def revoke_session(token):
    if not token:
        return
    configure_database()
    with _db_cursor() as cur:
        cur.execute(_sql("DELETE FROM qa_sessions WHERE token = ?"), (str(token).strip(),))


# ==============================================================================
# ESPACIOS DE TRABAJO AISLADOS POR USUARIO (CONFIG, REPORTES, CAPTURAS)
# ==============================================================================

def _default_template_config():
    if os.path.exists(TEMPLATE_CONFIG_PATH):
        try:
            with open(TEMPLATE_CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    return {
        "target_url": "http://127.0.0.1:8000/qa-sandbox",
        "api_contracts": [
            {
                "method": "GET",
                "endpoint": "/qa-sandbox/api/users/1",
                "expected_status": 200,
                "required_fields": ["id", "nombre", "email"],
            }
        ],
        "db_check": {"endpoint": "/qa-sandbox/api/db-check"},
        "auth": {"enabled": False},
    }


def _atomic_write_json(path, payload):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp_path = f"{path}.{os.getpid()}.{secrets.token_hex(4)}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=4, ensure_ascii=False)
    os.replace(tmp_path, path)


def get_user_workspace(username, workspaces_root=None):
    """Devuelve rutas completamente aisladas para el usuario autenticado."""
    clean_user = normalize_username(username)
    if not USERNAME_RE.match(clean_user):
        raise ValueError(f"Nombre de usuario inválido para workspace: '{username}'")

    root = os.path.abspath(workspaces_root or WORKSPACES_ROOT)
    user_dir = os.path.abspath(os.path.join(root, clean_user))
    if not (user_dir == root or user_dir.startswith(root + os.sep)):
        raise ValueError("Ruta de workspace fuera del directorio permitido.")

    screenshots_dir = os.path.join(user_dir, "screenshots")
    os.makedirs(screenshots_dir, exist_ok=True)

    return {
        "user_dir": user_dir,
        "config_path": os.path.join(user_dir, "qa.config.json"),
        "report_path": os.path.join(user_dir, "reporte_qa.json"),
        "screenshots_dir": screenshots_dir,
    }


def build_workspace_env(workspace):
    """Construye variables de entorno aisladas para subprocesos QA (pytest, Playwright, etc.)."""
    env = os.environ.copy()
    env["QA_CONFIG_PATH"] = workspace["config_path"]
    env["QA_REPORT_PATH"] = workspace["report_path"]
    env["QA_SCREENSHOTS_DIR"] = workspace["screenshots_dir"]
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def load_user_config(user_id, username, workspaces_root=None):
    """Carga la configuración del usuario desde BD y la sincroniza a su archivo aislado."""
    configure_database()
    ws = get_user_workspace(username, workspaces_root=workspaces_root)

    with _db_cursor() as cur:
        cur.execute(_sql("SELECT config_json FROM qa_user_configs WHERE user_id = ?"), (int(user_id),))
        row = cur.fetchone()

    if row and row[0]:
        try:
            cfg = json.loads(row[0])
            if isinstance(cfg, dict):
                if not os.path.exists(ws["config_path"]):
                    _atomic_write_json(ws["config_path"], cfg)
                return cfg
        except Exception:
            pass

    if os.path.exists(ws["config_path"]):
        try:
            with open(ws["config_path"], "r", encoding="utf-8") as f:
                cfg = json.load(f)
                if isinstance(cfg, dict):
                    save_user_config(user_id, username, cfg, workspaces_root=workspaces_root)
                    return cfg
        except Exception:
            pass

    default_cfg = _default_template_config()
    save_user_config(user_id, username, default_cfg, workspaces_root=workspaces_root)
    return default_cfg


def ensure_user_workspace_config(user_id, username, workspaces_root=None):
    return load_user_config(user_id, username, workspaces_root=workspaces_root)


def save_user_config(user_id, username, payload, workspaces_root=None):
    """Guarda la configuración aislada del usuario en BD y en su qa.config.json privado."""
    configure_database()
    ws = get_user_workspace(username, workspaces_root=workspaces_root)
    serialized = json.dumps(payload, indent=4, ensure_ascii=False)
    now_iso = _utc_now_iso()

    with _db_cursor() as cur:
        cur.execute(
            _sql(
                "INSERT INTO qa_user_configs (user_id, config_json, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(user_id) DO UPDATE SET config_json = excluded.config_json, updated_at = excluded.updated_at"
            ),
            (int(user_id), serialized, now_iso),
        )

    _atomic_write_json(ws["config_path"], payload)
    return ws["config_path"]
