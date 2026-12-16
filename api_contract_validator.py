import base64
import json
import os
import time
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


def _mask_secret(secret):
    text = str(secret or "").strip()
    if len(text) <= 8:
        return "***" if text else ""
    return f"{text[:6]}...{text[-4:]} ({len(text)} chars)"


def resolve_api_auth_headers(config, base_url=None, timeout=15, trace=None):
    """
    Construye los encabezados de autenticación para APIs (token estático, API Key,
    Basic Auth o login dinámico contra endpoint de backend).

    Retorna: (headers_dict, error_msg_or_None)
    """
    def _log(msg):
        if trace is not None:
            trace.append(msg)

    headers = {"Accept": "application/json"}
    auth_cfg = (config or {}).get("auth", {}) if isinstance(config, dict) else {}
    mode = detect_auth_mode(auth_cfg)

    if mode in ("none", "ui"):
        return headers, None

    if mode == "bearer_token":
        token = str(auth_cfg.get("token", "") or "").strip()
        if not token:
            msg = "Autenticación Bearer Token habilitada pero el campo 'token' está vacío."
            _log(f"[ERROR] {msg}")
            return headers, msg
        header_name = str(auth_cfg.get("header_name") or "Authorization").strip()
        prefix = auth_cfg.get("token_prefix", "Bearer")
        formatted = _format_auth_header_value(token, prefix)
        headers[header_name] = formatted
        _log(f"[OK] Header construido -> {header_name}: {_mask_secret(formatted)}")
        return headers, None

    if mode == "api_key":
        header_name = str(auth_cfg.get("header_name") or "X-API-Key").strip()
        api_key = str(auth_cfg.get("token") or auth_cfg.get("api_key") or "").strip()
        if not api_key:
            msg = f"Autenticación API Key habilitada pero no se suministró clave para '{header_name}'."
            _log(f"[ERROR] {msg}")
            return headers, msg
        headers[header_name] = api_key
        _log(f"[OK] Header construido -> {header_name}: {_mask_secret(api_key)}")
        return headers, None

    if mode == "basic":
        creds = auth_cfg.get("credentials", {}) if isinstance(auth_cfg.get("credentials"), dict) else {}
        user = str(creds.get("user", "") or "")
        password = str(creds.get("pass", "") or "")
        if not user:
            msg = "Autenticación Basic Auth habilitada pero el usuario está vacío."
            _log(f"[ERROR] {msg}")
            return headers, msg
        encoded = base64.b64encode(f"{user}:{password}".encode("utf-8")).decode("ascii")
        headers["Authorization"] = f"Basic {encoded}"
        _log(f"[OK] Basic Auth codificado para usuario '{user}' -> Authorization: Basic {_mask_secret(encoded)}")
        return headers, None

    if mode == "api_login":
        raw_login_url = str(auth_cfg.get("login_url", "") or "").strip()
        if not raw_login_url:
            msg = "Autenticación por API habilitada pero 'login_url' está vacía."
            _log(f"[ERROR] {msg}")
            return headers, msg

        origin = normalize_origin(base_url or (config or {}).get("target_url"))
        login_url = build_endpoint_url(origin, raw_login_url)
        login_method = normalize_method(auth_cfg.get("login_method", "POST"))
        login_payload, payload_err = parse_json_payload(auth_cfg.get("login_payload"))
        if payload_err:
            msg = f"Error en login_payload de autenticación API: {payload_err}"
            _log(f"[ERROR] {msg}")
            return headers, msg

        payload_keys = list(login_payload.keys()) if isinstance(login_payload, dict) else type(login_payload).__name__
        _log(f"[STEP 1] Petición {login_method} -> {login_url}")
        _log(f"[STEP 2] Payload JSON (claves: {payload_keys}, Content-Type: application/json)")

        t0 = time.perf_counter()
        try:
            resp = requests.request(
                method=login_method,
                url=login_url,
                headers={"Accept": "application/json", "Content-Type": "application/json"},
                json=login_payload if login_payload is not None else {},
                timeout=timeout,
            )
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            _log(f"[STEP 3] Respuesta recibida: HTTP {resp.status_code} ({elapsed_ms} ms)")
        except Exception as exc:
            msg = f"No se pudo autenticar contra '{login_url}': {exc}"
            _log(f"[ERROR] {msg}")
            return headers, msg

        if not (200 <= resp.status_code < 300):
            preview = (resp.text or "").strip().replace("\n", " ")[:180]
            msg = f"Fallo al obtener token en '{login_url}' (HTTP {resp.status_code})."
            _log(f"[ERROR] {msg}" + (f" Respuesta: {preview}" if preview else ""))
            return headers, msg

        try:
            body = resp.json()
            top_keys = list(body.keys()) if isinstance(body, dict) else type(body).__name__
            _log(f"[STEP 4] JSON válido recibido (claves raíz: {top_keys})")
        except Exception:
            msg = f"El endpoint de login '{login_url}' no devolvió JSON válido."
            _log(f"[ERROR] {msg}")
            return headers, msg

        token_path = str(auth_cfg.get("token_path", "") or "").strip()
        token_value = None
        matched_path = token_path
        if token_path:
            token_value = extract_by_path(body, token_path)
        else:
            for candidate in DEFAULT_TOKEN_CANDIDATES:
                val = extract_by_path(body, candidate)
                if isinstance(val, str) and val.strip():
                    token_value = val.strip()
                    matched_path = candidate
                    break

        if not token_value or not isinstance(token_value, str):
            hint = f" en la ruta '{token_path}'" if token_path else " (rutas probadas: token, access_token, data.token)"
            msg = f"Login HTTP {resp.status_code} exitoso, pero no se encontró el token{hint}."
            _log(f"[ERROR] {msg}")
            return headers, msg

        header_name = str(auth_cfg.get("header_name") or "Authorization").strip()
        prefix = auth_cfg.get("token_prefix", "Bearer")
        formatted = _format_auth_header_value(token_value, prefix)
        headers[header_name] = formatted
        _log(f"[OK] Token extraído de '{matched_path}' -> {header_name}: {_mask_secret(formatted)}")
        return headers, None

    msg = f"Modo de autenticación no reconocido: '{mode}'."
    _log(f"[ERROR] {msg}")
    return headers, msg


def run_auth_connection_test(config, timeout=12):
    """
    Ejecuta una prueba real de conectividad/autenticación para la modalidad configurada
    y devuelve (ok: bool, command_label: str, terminal_output: str).
    """
    auth_cfg = (config or {}).get("auth", {}) if isinstance(config, dict) else {}
    target_url = str((config or {}).get("target_url") or "http://127.0.0.1:8000").strip()
    origin = normalize_origin(target_url)
    mode = detect_auth_mode(auth_cfg)
    cmd_label = f"auth-test --mode {mode} --target {origin}"
    logs = [f"$ {cmd_label}", f"[INFO] Modalidad activa: {mode}"]

    if mode == "none":
        logs.append("[WARN] La autenticación está deshabilitada.")
        return False, cmd_label, "\n".join(logs)

    if mode == "ui":
        login_url = str(auth_cfg.get("login_url", "") or "").strip()
        user_sel = str(auth_cfg.get("username_selector", "") or "").strip()
        pass_sel = str(auth_cfg.get("password_selector", "") or "").strip()
        submit_sel = str(auth_cfg.get("submit_selector", "") or "").strip()
        creds = auth_cfg.get("credentials", {}) if isinstance(auth_cfg.get("credentials"), dict) else {}
        user_val = str(creds.get("user", "") or "")
        pass_val = str(creds.get("pass", "") or "")

        missing = [
            name for name, val in (
                ("URL de Login", login_url),
                ("Selector de Usuario", user_sel),
                ("Selector de Contraseña", pass_sel),
                ("Selector Botón Submit", submit_sel),
                ("Usuario", user_val),
                ("Contraseña", pass_val),
            ) if not val
        ]
        if missing:
            logs.append(f"[ERROR] Faltan campos requeridos para UI: {', '.join(missing)}")
            return False, cmd_label, "\n".join(logs)

        try:
            from playwright.sync_api import sync_playwright
        except Exception as exc:
            logs.append(f"[ERROR] Playwright no disponible: {exc}")
            return False, cmd_label, "\n".join(logs)

        full_login_url = build_endpoint_url(origin, login_url)
        logs.append(f"[STEP 1] Iniciando Chromium headless (Playwright)...")
        t0 = time.perf_counter()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                context = browser.new_context(viewport={"width": 1280, "height": 720})
                page = context.new_page()
                logs.append(f"[STEP 2] Navegando a {full_login_url}...")
                resp = page.goto(full_login_url, wait_until="domcontentloaded", timeout=int(timeout * 1000))
                status = resp.status if resp else "N/A"
                logs.append(f"[INFO] Página cargada (HTTP {status})")
                if resp and resp.status >= 400:
                    browser.close()
                    logs.append(f"[ERROR] La página de login respondió HTTP {resp.status}.")
                    return False, cmd_label, "\n".join(logs)

                logs.append(f"[STEP 3] Llenando usuario ({user_sel}) y contraseña ({pass_sel})...")
                page.fill(user_sel, user_val, timeout=5000)
                page.fill(pass_sel, pass_val, timeout=5000)
                logs.append(f"[STEP 4] Pulsando submit ({submit_sel})...")
                page.click(submit_sel, timeout=5000)
                try:
                    page.wait_for_load_state("networkidle", timeout=int(timeout * 1000))
                except Exception:
                    pass
                cookies = context.cookies()
                final_url = page.url
                elapsed_ms = int((time.perf_counter() - t0) * 1000)
                browser.close()

            logs.append(f"[STEP 5] Flujo completado en {elapsed_ms} ms | URL actual: {final_url}")
            logs.append(f"[INFO] Cookies registradas en sesión: {len(cookies)}")
            logs.append("[RESULT] PASS - Formulario web enviado y sesión procesada correctamente.")
            return True, cmd_label, "\n".join(logs)
        except Exception as exc:
            logs.append(f"[ERROR] Fallo durante prueba UI con Playwright: {exc}")
            logs.append("[RESULT] FAIL - No se pudo completar el inicio de sesión por interfaz.")
            return False, cmd_label, "\n".join(logs)

    # Modalidades API / Backend: bearer_token, api_login, api_key, basic
    headers, auth_err = resolve_api_auth_headers(config, target_url, timeout=timeout, trace=logs)
    if auth_err:
        logs.append("[RESULT] FAIL - No se pudieron validar las credenciales.")
        return False, cmd_label, "\n".join(logs)

    # Si hay algún endpoint GET en api_contracts, usarlo para verificar aceptación real del header; si no, probar target_url
    contracts = get_valid_contracts(config)
    probe_url = None
    for c in contracts:
        if normalize_method(c.get("method", "GET")) == "GET":
            probe_url = build_endpoint_url(origin, c.get("endpoint"))
            break
    if not probe_url and mode != "api_login":
        probe_url = build_endpoint_url(origin, target_url)

    if probe_url:
        logs.append(f"[STEP 5] Verificando aceptación del encabezado con GET -> {probe_url}")
        t1 = time.perf_counter()
        try:
            probe_resp = requests.get(probe_url, headers=headers, timeout=timeout)
            probe_ms = int((time.perf_counter() - t1) * 1000)
            logs.append(f"[INFO] Respuesta de verificación: HTTP {probe_resp.status_code} ({probe_ms} ms)")
            if probe_resp.status_code in (401, 403):
                logs.append("[ERROR] El servidor rechazó las credenciales (HTTP 401/403).")
                logs.append("[RESULT] FAIL - Conexión realizada, pero acceso no autorizado.")
                return False, cmd_label, "\n".join(logs)
            if probe_resp.status_code >= 500:
                logs.append(f"[ERROR] Error del servidor al verificar endpoint (HTTP {probe_resp.status_code}).")
                logs.append("[RESULT] FAIL - Error interno del servidor destino.")
                return False, cmd_label, "\n".join(logs)
        except Exception as exc:
            logs.append(f"[ERROR] No se pudo conectar a '{probe_url}': {exc}")
            logs.append("[RESULT] FAIL - Error de conexión hacia el servidor.")
            return False, cmd_label, "\n".join(logs)

    logs.append("[RESULT] PASS - Autenticación verificada sin errores.")
    return True, cmd_label, "\n".join(logs)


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
