import base64
import json
import os
from urllib.parse import urlparse

import requests


SUPPORTED_HTTP_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS")
DEFAULT_TOKEN_CANDIDATES = (
    "token",
    "access_token",
    "plainTextToken",
    "jwt",
    "data.token",
    "data.access_token",
    "data.plainTextToken",
    "result.token",
    "result.access_token",
)


def load_qa_config(config_path=None):
    """Carga qa.config.json buscando en la ruta indicada, directorio del script o CWD."""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = []
    if config_path:
        candidates.append(config_path)
    candidates.extend([
        os.path.join(script_dir, "qa.config.json"),
        os.path.join(os.getcwd(), "qa.config.json"),
        "qa.config.json",
    ])

    seen = set()
    for path in candidates:
        norm = os.path.abspath(path)
        if norm in seen:
            continue
        seen.add(norm)
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return data
            except Exception:
                return {}
    return {}


def normalize_origin(base_url):
    raw = str(base_url or "http://127.0.0.1:8000").strip()
    if not raw.startswith(("http://", "https://")):
        raw = f"http://{raw}"
    parsed = urlparse(raw)
    return f"{parsed.scheme}://{parsed.netloc}"


def build_endpoint_url(origin, raw_endpoint):
    ep = str(raw_endpoint or "").strip()
    if ep.startswith(("http://", "https://")):
        return ep
    return f"{origin}/{ep.lstrip('/')}"


def normalize_method(raw_method):
    method = str(raw_method or "GET").strip().upper()
    return method if method in SUPPORTED_HTTP_METHODS else "GET"


def normalize_expected_status(raw_status):
    if raw_status is None or str(raw_status).strip() == "":
        return 200
    try:
        val = int(float(raw_status))
        return val if 100 <= val <= 599 else 200
    except (TypeError, ValueError):
        return 200


def parse_json_payload(raw_payload):
    """Devuelve (payload_obj, error_msg). Acepta dict, list, None o string JSON."""
    if raw_payload is None:
        return None, None
    if isinstance(raw_payload, (dict, list)):
        return raw_payload, None
    text = str(raw_payload).strip()
    if not text:
        return None, None
    try:
        parsed = json.loads(text)
        return parsed, None
    except json.JSONDecodeError as exc:
        return None, f"Payload JSON inválido: {exc.msg} (línea {exc.lineno}, col {exc.colno})."


def extract_by_path(data, path):
    """Extrae un valor de un JSON usando notación por puntos (ej. 'data.token')."""
    if not path or data is None:
        return None
    if isinstance(data, dict) and path in data:
        return data[path]

    current = data
    for part in str(path).split("."):
        if isinstance(current, list):
            if not current:
                return None
            current = current[0]
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


def has_field(data, field_path):
    """Verifica si una clave (simple o anidada con puntos) existe en el objeto JSON."""
    if not isinstance(data, dict):
        return False
    if field_path in data:
        return True

    current = data
    for part in str(field_path).split("."):
        if isinstance(current, list):
            if not current:
                return False
            current = current[0]
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return False
    return True


def detect_auth_mode(auth_cfg):
    """Determina el modo de autenticación manteniendo compatibilidad con configs previas."""
    if not isinstance(auth_cfg, dict) or not auth_cfg.get("enabled", False):
        return "none"
    explicit = str(auth_cfg.get("mode", "") or "").strip().lower()
    if explicit:
        return explicit
    # Compatibilidad con el formato anterior basado en selectores UI
    if auth_cfg.get("username_selector") or auth_cfg.get("password_selector"):
        return "ui"
    if auth_cfg.get("token"):
        return "bearer_token"
    return "ui"


def _format_auth_header_value(token, prefix):
    clean_token = str(token or "").strip()
    clean_prefix = str(prefix or "").strip()
    if not clean_token:
        return ""
    if clean_prefix:
        lower_prefix = f"{clean_prefix.lower()} "
        if clean_token.lower().startswith(lower_prefix):
            return clean_token
        return f"{clean_prefix} {clean_token}"
    return clean_token


def resolve_api_auth_headers(config, base_url=None, timeout=15):
    """
    Construye los encabezados de autenticación para APIs (token estático, API Key,
    Basic Auth o login dinámico contra endpoint de backend).

    Retorna: (headers_dict, error_msg_or_None)
    """
    headers = {"Accept": "application/json"}
    auth_cfg = (config or {}).get("auth", {}) if isinstance(config, dict) else {}
    mode = detect_auth_mode(auth_cfg)

    if mode in ("none", "ui"):
        return headers, None

    if mode == "bearer_token":
        token = str(auth_cfg.get("token", "") or "").strip()
        if not token:
            return headers, "Autenticación Bearer Token habilitada pero el campo 'token' está vacío."
        header_name = str(auth_cfg.get("header_name") or "Authorization").strip()
        prefix = auth_cfg.get("token_prefix", "Bearer")
        headers[header_name] = _format_auth_header_value(token, prefix)
        return headers, None

    if mode == "api_key":
        header_name = str(auth_cfg.get("header_name") or "X-API-Key").strip()
        api_key = str(auth_cfg.get("token") or auth_cfg.get("api_key") or "").strip()
        if not api_key:
            return headers, f"Autenticación API Key habilitada pero no se suministró clave para '{header_name}'."
        headers[header_name] = api_key
        return headers, None

    if mode == "basic":
        creds = auth_cfg.get("credentials", {}) if isinstance(auth_cfg.get("credentials"), dict) else {}
        user = str(creds.get("user", "") or "")
        password = str(creds.get("pass", "") or "")
        if not user:
            return headers, "Autenticación Basic Auth habilitada pero el usuario está vacío."
        encoded = base64.b64encode(f"{user}:{password}".encode("utf-8")).decode("ascii")
        headers["Authorization"] = f"Basic {encoded}"
        return headers, None

    if mode == "api_login":
        raw_login_url = str(auth_cfg.get("login_url", "") or "").strip()
        if not raw_login_url:
            return headers, "Autenticación por API habilitada pero 'login_url' está vacía."

        origin = normalize_origin(base_url or (config or {}).get("target_url"))
        login_url = build_endpoint_url(origin, raw_login_url)
        login_method = normalize_method(auth_cfg.get("login_method", "POST"))
        login_payload, payload_err = parse_json_payload(auth_cfg.get("login_payload"))
        if payload_err:
            return headers, f"Error en login_payload de autenticación API: {payload_err}"

        try:
            resp = requests.request(
                method=login_method,
                url=login_url,
                headers={"Accept": "application/json", "Content-Type": "application/json"},
                json=login_payload if login_payload is not None else {},
                timeout=timeout,
            )
        except Exception as exc:
            return headers, f"No se pudo autenticar contra '{login_url}': {exc}"

        if not (200 <= resp.status_code < 300):
            return headers, f"Fallo al obtener token en '{login_url}' (HTTP {resp.status_code})."

        try:
            body = resp.json()
        except Exception:
            return headers, f"El endpoint de login '{login_url}' no devolvió JSON válido."

        token_path = str(auth_cfg.get("token_path", "") or "").strip()
        token_value = None
        if token_path:
            token_value = extract_by_path(body, token_path)
        else:
            for candidate in DEFAULT_TOKEN_CANDIDATES:
                val = extract_by_path(body, candidate)
                if isinstance(val, str) and val.strip():
                    token_value = val.strip()
                    break

        if not token_value or not isinstance(token_value, str):
            hint = f" en la ruta '{token_path}'" if token_path else " (rutas probadas: token, access_token, data.token)"
            return headers, f"Login HTTP {resp.status_code} exitoso, pero no se encontró el token{hint}."

        header_name = str(auth_cfg.get("header_name") or "Authorization").strip()
        prefix = auth_cfg.get("token_prefix", "Bearer")
        headers[header_name] = _format_auth_header_value(token_value, prefix)
        return headers, None

    return headers, f"Modo de autenticación no reconocido: '{mode}'."


def _send_via_requests(session, method, url, headers, payload, timeout=15):
    kwargs = {"headers": headers, "timeout": timeout}
    if payload is not None:
        kwargs["json"] = payload
    resp = session.request(method=method, url=url, **kwargs)
    return resp.status_code, resp.text


def _send_via_playwright(page, method, url, headers, payload, timeout=15000):
    kwargs = {"method": method, "headers": headers, "timeout": timeout}
    if payload is not None:
        kwargs["data"] = payload
    resp = page.request.fetch(url, **kwargs)
    return resp.status, resp.text()


def evaluate_api_contract(contract, origin, base_headers, page=None, session=None, timeout=15):
    """
    Evalúa un contrato API individual con cualquier método HTTP (GET, POST, PUT,
    PATCH, DELETE, etc.), payload JSON opcional, código HTTP esperado y validación
    de campos requeridos (incluyendo rutas anidadas).
    """
    raw_ep = str(contract.get("endpoint", "") or "").strip()
    method = normalize_method(contract.get("method", "GET"))
    expected_status = normalize_expected_status(contract.get("expected_status", 200))
    full_ep = build_endpoint_url(origin, raw_ep)

    raw_fields = contract.get("required_fields", [])
    if isinstance(raw_fields, list):
        campos_requeridos = [str(f).strip() for f in raw_fields if str(f).strip()]
    elif isinstance(raw_fields, str):
        campos_requeridos = [f.strip() for f in raw_fields.split(",") if f.strip()]
    else:
        campos_requeridos = []

    payload, payload_err = parse_json_payload(contract.get("payload"))
    if payload_err:
        return {
            "metodo": method,
            "ruta": raw_ep,
            "endpoint": full_ep,
            "estado": "FAIL",
            "http_status": None,
            "http_esperado": expected_status,
            "campos_requeridos": campos_requeridos,
            "campos_faltantes": [],
            "razon": payload_err,
        }

    req_headers = dict(base_headers or {"Accept": "application/json"})
    extra_headers = contract.get("headers")
    if isinstance(extra_headers, dict):
        req_headers.update({str(k): str(v) for k, v in extra_headers.items()})
    if payload is not None and "Content-Type" not in req_headers:
        req_headers["Content-Type"] = "application/json"

    try:
        if page is not None:
            http_status, body_text = _send_via_playwright(
                page, method, full_ep, req_headers, payload, timeout=int(timeout * 1000)
            )
        else:
            active_session = session or requests.Session()
            http_status, body_text = _send_via_requests(
                active_session, method, full_ep, req_headers, payload, timeout=timeout
            )
    except Exception as exc:
        return {
            "metodo": method,
            "ruta": raw_ep,
            "endpoint": full_ep,
            "estado": "FAIL",
            "http_status": None,
            "http_esperado": expected_status,
            "campos_requeridos": campos_requeridos,
            "campos_faltantes": [],
            "razon": f"Excepción al ejecutar {method} {full_ep}: {exc}",
        }

    if http_status != expected_status:
        return {
            "metodo": method,
            "ruta": raw_ep,
            "endpoint": full_ep,
            "estado": "FAIL",
            "http_status": http_status,
            "http_esperado": expected_status,
            "campos_requeridos": campos_requeridos,
            "campos_faltantes": [],
            "razon": f"Código HTTP inesperado: se recibió {http_status} y se esperaba {expected_status}.",
        }

    # Si no se exigen campos (ej. DELETE 204 No Content o HEAD), basta con el código HTTP
    if not campos_requeridos:
        if body_text and body_text.strip():
            try:
                json.loads(body_text)
            except Exception:
                pass
        return {
            "metodo": method,
            "ruta": raw_ep,
            "endpoint": full_ep,
            "estado": "PASS",
            "http_status": http_status,
            "http_esperado": expected_status,
            "campos_requeridos": [],
            "campos_faltantes": [],
            "razon": f"Contrato {method} cumplido (HTTP {http_status} conforme).",
        }

    if not body_text or not body_text.strip():
        return {
            "metodo": method,
            "ruta": raw_ep,
            "endpoint": full_ep,
            "estado": "FAIL",
            "http_status": http_status,
            "http_esperado": expected_status,
            "campos_requeridos": campos_requeridos,
            "campos_faltantes": campos_requeridos,
            "razon": f"Respuesta vacía (HTTP {http_status}). Faltan campos requeridos: {campos_requeridos}.",
        }

    try:
        data = json.loads(body_text)
    except Exception:
        return {
            "metodo": method,
            "ruta": raw_ep,
            "endpoint": full_ep,
            "estado": "FAIL",
            "http_status": http_status,
            "http_esperado": expected_status,
            "campos_requeridos": campos_requeridos,
            "campos_faltantes": campos_requeridos,
            "razon": "La respuesta no es JSON válido (posible redirección HTML o error de formato).",
        }

    if isinstance(data, list):
        if len(data) == 0:
            return {
                "metodo": method,
                "ruta": raw_ep,
                "endpoint": full_ep,
                "estado": "FAIL",
                "http_status": http_status,
                "http_esperado": expected_status,
                "campos_requeridos": campos_requeridos,
                "campos_faltantes": campos_requeridos,
                "razon": f"Respuesta JSON vacía ([]). Faltan campos: {campos_requeridos}.",
            }
        target_obj = data[0]
    else:
        target_obj = data

    if not isinstance(target_obj, dict):
        return {
            "metodo": method,
            "ruta": raw_ep,
            "endpoint": full_ep,
            "estado": "FAIL",
            "http_status": http_status,
            "http_esperado": expected_status,
            "campos_requeridos": campos_requeridos,
            "campos_faltantes": campos_requeridos,
            "razon": "La respuesta JSON no es un objeto válido para validar campos.",
        }

    missing = [c for c in campos_requeridos if not has_field(target_obj, c)]
    if missing:
        return {
            "metodo": method,
            "ruta": raw_ep,
            "endpoint": full_ep,
            "estado": "FAIL",
            "http_status": http_status,
            "http_esperado": expected_status,
            "campos_requeridos": campos_requeridos,
            "campos_faltantes": missing,
            "razon": f"Contrato {method} violado. Faltan campos: {missing}.",
        }

    return {
        "metodo": method,
        "ruta": raw_ep,
        "endpoint": full_ep,
        "estado": "PASS",
        "http_status": http_status,
        "http_esperado": expected_status,
        "campos_requeridos": campos_requeridos,
        "campos_faltantes": [],
        "razon": f"Contrato {method} cumplido correctamente (HTTP {http_status} y estructura JSON válida).",
    }


def get_valid_contracts(config):
    raw_contracts = (config or {}).get("api_contracts", [])
    if not isinstance(raw_contracts, list):
        return []
    return [
        c for c in raw_contracts
        if isinstance(c, dict) and str(c.get("endpoint", "") or "").strip()
    ]
