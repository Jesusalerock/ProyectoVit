import os
import sys
import json
import subprocess
import pandas as pd
import streamlit as st

from api_contract_validator import (
    detect_auth_mode,
    normalize_expected_status,
    normalize_method,
    parse_json_payload,
    run_auth_connection_test,
)
from auth_manager import load_user_config, save_user_config

CONFIG_PATH_DEFAULT = "qa.config.json"

AUTH_MODE_OPTIONS = {
    "bearer_token": "🔑 Bearer Token estático (Sanctum / JWT / OAuth)",
    "api_login": "🤖 Login por API / Backend (Obtener token automáticamente)",
    "api_key": "🗝️ API Key / Header personalizado",
    "basic": "🔒 HTTP Basic Auth (Usuario y contraseña)",
    "ui": "🌐 Formulario Web (Interfaz UI con Playwright)",
}
AUTH_MODE_KEYS = list(AUTH_MODE_OPTIONS.keys())
CONTRACT_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"]


def load_json_config(path=CONFIG_PATH_DEFAULT):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            return {}
    return {}


def _contracts_to_df(apis):
    rows = []
    if isinstance(apis, list):
        for item in apis:
            if isinstance(item, dict):
                method = normalize_method(item.get("method", "GET"))
                if method not in CONTRACT_METHODS:
                    method = "GET"
                ep = str(item.get("endpoint", "") or "").strip()
                expected_status = normalize_expected_status(item.get("expected_status", 200))
                rf = item.get("required_fields", [])
                if isinstance(rf, list):
                    rf_str = ", ".join(str(f).strip() for f in rf if str(f).strip())
                else:
                    rf_str = str(rf or "").strip()

                raw_payload = item.get("payload")
                if isinstance(raw_payload, (dict, list)):
                    payload_str = json.dumps(raw_payload, ensure_ascii=False)
                elif raw_payload is None:
                    payload_str = ""
                else:
                    payload_str = str(raw_payload).strip()

                if ep or rf_str or payload_str:
                    rows.append({
                        "method": method,
                        "endpoint": ep,
                        "expected_status": expected_status,
                        "required_fields": rf_str,
                        "payload": payload_str,
                    })
    return pd.DataFrame(
        rows,
        columns=["method", "endpoint", "expected_status", "required_fields", "payload"],
    )


def _normalize_saved_urls(raw_urls):
    seen = set()
    cleaned = []
    if isinstance(raw_urls, list):
        for item in raw_urls:
            val = str(item or "").strip()
            if val and val not in seen:
                seen.add(val)
                cleaned.append(val)
    return cleaned


def _on_select_saved_url():
    chosen = st.session_state.get("cfg_saved_url_select", "__manual__")
    if chosen and chosen != "__manual__":
        st.session_state["cfg_target_url"] = chosen


def _on_save_current_url(cfg, config_path, user):
    candidate = st.session_state.get("cfg_target_url", "").strip()
    saved_urls = list(st.session_state.get("cfg_saved_urls", []))
    if not candidate:
        st.session_state["cfg_url_feedback"] = ("warning", "⚠️ Escribe una URL antes de guardarla.")
        return
    if candidate in saved_urls:
        st.session_state["cfg_saved_url_select"] = candidate
        st.session_state["cfg_url_feedback"] = ("info", "ℹ️ Esa URL ya se encontraba guardada.")
        return
    new_saved = saved_urls + [candidate]
    st.session_state["cfg_saved_urls"] = new_saved
    st.session_state["cfg_saved_url_select"] = candidate
    _persist_saved_urls(cfg, new_saved, config_path, user)
    st.session_state["cfg_url_feedback"] = ("success", f"✅ URL guardada: `{candidate}`")


def _on_delete_saved_url(cfg, config_path, user):
    selected = st.session_state.get("cfg_saved_url_select", "__manual__")
    saved_urls = list(st.session_state.get("cfg_saved_urls", []))
    if not selected or selected == "__manual__":
        return
    new_saved = [u for u in saved_urls if u != selected]
    st.session_state["cfg_saved_urls"] = new_saved
    st.session_state["cfg_saved_url_select"] = "__manual__"
    _persist_saved_urls(cfg, new_saved, config_path, user)
    st.session_state["cfg_url_feedback"] = ("info", f"🗑️ URL eliminada de tus guardadas: `{selected}`")


def _persist_saved_urls(cfg, saved_urls, config_path=CONFIG_PATH_DEFAULT, user=None):
    updated = dict(cfg or {})
    updated["saved_urls"] = list(saved_urls)
    if user is not None:
        save_user_config(user["id"], user["username"], updated)
    else:
        os.makedirs(os.path.dirname(os.path.abspath(config_path)), exist_ok=True)
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(updated, f, indent=4, ensure_ascii=False)


def _init_state(cfg):
    apis = cfg.get("api_contracts", [])
    auth_cfg = cfg.get("auth", {}) if isinstance(cfg.get("auth"), dict) else {}
    creds = auth_cfg.get("credentials", {}) if isinstance(auth_cfg.get("credentials"), dict) else {}

    detected_mode = detect_auth_mode(auth_cfg)
    if detected_mode not in AUTH_MODE_OPTIONS:
        detected_mode = "bearer_token"

    raw_login_payload = auth_cfg.get("login_payload")
    if isinstance(raw_login_payload, (dict, list)):
        login_payload_str = json.dumps(raw_login_payload, indent=2, ensure_ascii=False)
    elif isinstance(raw_login_payload, str) and raw_login_payload.strip():
        login_payload_str = raw_login_payload.strip()
    else:
        login_payload_str = '{\n  "email": "",\n  "password": ""\n}'

    target_val = cfg.get("target_url", "http://127.0.0.1:8000/qa-sandbox")
    saved_urls = _normalize_saved_urls(cfg.get("saved_urls", []))
    st.session_state["cfg_target_url"] = target_val
    st.session_state["cfg_saved_urls"] = saved_urls
    st.session_state["cfg_saved_url_select"] = target_val if target_val in saved_urls else "__manual__"
    st.session_state["cfg_api_df"] = _contracts_to_df(apis)
    st.session_state["cfg_db_endpoint"] = cfg.get("db_check", {}).get("endpoint", "")

    st.session_state["cfg_auth_enabled"] = bool(auth_cfg.get("enabled", False))
    st.session_state["cfg_auth_mode"] = detected_mode
    st.session_state["cfg_auth_token"] = str(auth_cfg.get("token") or auth_cfg.get("api_key") or "")
    st.session_state["cfg_auth_header_name"] = str(
        auth_cfg.get("header_name") or "Authorization"
    )
    st.session_state["cfg_auth_api_key_header"] = str(
        (auth_cfg.get("header_name") if detected_mode == "api_key" else None) or "X-API-Key"
    )
    st.session_state["cfg_auth_token_prefix"] = str(auth_cfg.get("token_prefix", "Bearer"))
    st.session_state["cfg_auth_login_method"] = normalize_method(auth_cfg.get("login_method", "POST"))
    if st.session_state["cfg_auth_login_method"] not in ("POST", "PUT", "GET"):
        st.session_state["cfg_auth_login_method"] = "POST"
    st.session_state["cfg_auth_login_payload"] = login_payload_str
    st.session_state["cfg_auth_token_path"] = str(auth_cfg.get("token_path", "") or "")

    st.session_state["cfg_auth_url"] = str(auth_cfg.get("login_url", "") or "")
    st.session_state["cfg_auth_user_sel"] = str(auth_cfg.get("username_selector", "") or "")
    st.session_state["cfg_auth_pass_sel"] = str(auth_cfg.get("password_selector", "") or "")
    st.session_state["cfg_auth_submit_sel"] = str(auth_cfg.get("submit_selector", "") or "")
    st.session_state["cfg_auth_user"] = str(creds.get("user", "") or "")
    st.session_state["cfg_auth_pass"] = str(creds.get("pass", "") or "")
    st.session_state.pop("cfg_auth_test_result", None)
    st.session_state.pop("cfg_url_feedback", None)
    st.session_state["cfg_synced"] = True


def _serialize_api_contracts(edited_df):
    api_list = []
    validation_errors = []
    if edited_df is None or edited_df.empty:
        return api_list, validation_errors

    for idx, row in edited_df.iterrows():
        raw_method = row.get("method")
        raw_ep = row.get("endpoint")
        raw_status = row.get("expected_status")
        raw_flds = row.get("required_fields")
        raw_payload = row.get("payload")

        ep = "" if pd.isna(raw_ep) else str(raw_ep).strip()
        if not ep:
            continue

        method = normalize_method("GET" if pd.isna(raw_method) else raw_method)
        expected_status = normalize_expected_status(200 if pd.isna(raw_status) else raw_status)
        flds = "" if pd.isna(raw_flds) else str(raw_flds).strip()
        payload_text = "" if pd.isna(raw_payload) else str(raw_payload).strip()

        parsed_payload, payload_err = parse_json_payload(payload_text)
        if payload_err:
            validation_errors.append(f"Fila #{int(idx) + 1} ({method} {ep}): {payload_err}")

        entry = {
            "method": method,
            "endpoint": ep,
            "expected_status": expected_status,
            "required_fields": [f.strip() for f in flds.split(",") if f.strip()],
        }
        if parsed_payload is not None:
            entry["payload"] = parsed_payload
        api_list.append(entry)

    return api_list, validation_errors


def _build_payload(edited_api_df=None):
    url_val = st.session_state.get("cfg_target_url", "").strip()
    if not url_val:
        url_val = "http://127.0.0.1:8000/qa-sandbox"

    api_list, validation_errors = _serialize_api_contracts(edited_api_df)

    db_ep = st.session_state.get("cfg_db_endpoint", "").strip()
    db_dict = {"endpoint": db_ep} if db_ep else {}

    auth_on = st.session_state.get("cfg_auth_enabled", False)
    if auth_on:
        mode = st.session_state.get("cfg_auth_mode", "bearer_token")
        if mode == "bearer_token":
            auth_dict = {
                "enabled": True,
                "mode": "bearer_token",
                "token": st.session_state.get("cfg_auth_token", "").strip(),
                "header_name": st.session_state.get("cfg_auth_header_name", "Authorization").strip() or "Authorization",
                "token_prefix": st.session_state.get("cfg_auth_token_prefix", "Bearer").strip(),
            }
        elif mode == "api_key":
            auth_dict = {
                "enabled": True,
                "mode": "api_key",
                "header_name": st.session_state.get("cfg_auth_api_key_header", "X-API-Key").strip() or "X-API-Key",
                "token": st.session_state.get("cfg_auth_token", "").strip(),
            }
        elif mode == "api_login":
            raw_lp = st.session_state.get("cfg_auth_login_payload", "")
            parsed_lp, lp_err = parse_json_payload(raw_lp)
            if lp_err:
                validation_errors.append(f"Autenticación API (login_payload): {lp_err}")
                parsed_lp = {}
            auth_dict = {
                "enabled": True,
                "mode": "api_login",
                "login_url": st.session_state.get("cfg_auth_url", "").strip(),
                "login_method": st.session_state.get("cfg_auth_login_method", "POST"),
                "login_payload": parsed_lp if parsed_lp is not None else {},
                "token_path": st.session_state.get("cfg_auth_token_path", "").strip(),
                "header_name": st.session_state.get("cfg_auth_header_name", "Authorization").strip() or "Authorization",
                "token_prefix": st.session_state.get("cfg_auth_token_prefix", "Bearer").strip(),
            }
        elif mode == "basic":
            auth_dict = {
                "enabled": True,
                "mode": "basic",
                "credentials": {
                    "user": st.session_state.get("cfg_auth_user", "").strip(),
                    "pass": st.session_state.get("cfg_auth_pass", "").strip(),
                },
            }
        else:
            auth_dict = {
                "enabled": True,
                "mode": "ui",
                "login_url": st.session_state.get("cfg_auth_url", "").strip(),
                "username_selector": st.session_state.get("cfg_auth_user_sel", "").strip(),
                "password_selector": st.session_state.get("cfg_auth_pass_sel", "").strip(),
                "submit_selector": st.session_state.get("cfg_auth_submit_sel", "").strip(),
                "credentials": {
                    "user": st.session_state.get("cfg_auth_user", "").strip(),
                    "pass": st.session_state.get("cfg_auth_pass", "").strip(),
                },
            }
    else:
        auth_dict = {"enabled": False}

    payload = {
        "target_url": url_val,
        "saved_urls": _normalize_saved_urls(st.session_state.get("cfg_saved_urls", [])),
        "dark_mode": bool(st.session_state.get("vit_dark_mode", False)),
        "api_contracts": api_list,
        "db_check": db_dict,
        "auth": auth_dict,
    }
    return payload, validation_errors


def save_config_to_file(payload, path=CONFIG_PATH_DEFAULT, user=None):
    if user is not None:
        save_user_config(user["id"], user["username"], payload)
    else:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=4, ensure_ascii=False)
    st.session_state.pop("cfg_synced", None)
    st.session_state.pop("cfg_synced_user", None)
    st.session_state.pop("cfg_api_editor", None)


def render_config_editor(config_path=CONFIG_PATH_DEFAULT, user=None, workspace_env=None):
    user_marker = user["username"] if user else "__global__"
    if user is not None:
        cfg = load_user_config(user["id"], user["username"])
    else:
        cfg = load_json_config(config_path)

    if st.session_state.get("cfg_synced_user") != user_marker or "cfg_synced" not in st.session_state:
        st.session_state.pop("cfg_api_editor", None)
        _init_state(cfg)
        st.session_state["cfg_synced_user"] = user_marker

    scope_label = f"Espacio aislado de @{user['username']}" if user else "qa.config.json"

    is_dark = st.session_state.get("vit_dark_mode", False)
    card_bg = "#131E32" if is_dark else "#E8EEF5"
    card_border = "#1E293B" if is_dark else "#C4D0DF"
    title_color = "#F8FAFC" if is_dark else "#0B2545"
    desc_color = "#94A3B8" if is_dark else "#475569"

    st.markdown(f"""
    <div class="vit-section-card" style="background-color: {card_bg} !important; border: 1px solid {card_border} !important; border-radius: 8px; padding: 14px 18px; margin-bottom: 16px;">
        <div class="vit-section-title" style="color: {title_color} !important; font-weight: 700; font-size: 0.95rem;">⚙️ Configuración del Entorno de Auditoría ({scope_label})</div>
        <div class="vit-section-desc" style="color: {desc_color} !important; font-size: 0.8rem; margin-top: 2px;">
            Define la URL objetivo, contratos API, base de datos y autenticación por token/API o interfaz web. 
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("##### 🌐 URL Base / Objetivo a Auditar")
    saved_urls = list(st.session_state.get("cfg_saved_urls", []))
    if saved_urls:
        url_options = ["__manual__"] + saved_urls
        if st.session_state.get("cfg_saved_url_select") not in url_options:
            st.session_state["cfg_saved_url_select"] = "__manual__"

        sel_col, del_col = st.columns([5.2, 0.8])
        with sel_col:
            st.selectbox(
                "URLs Guardadas (Acceso Rápido):",
                options=url_options,
                format_func=lambda u: "✍️ Escribir URL manualmente" if u == "__manual__" else f"🌐 {u}",
                key="cfg_saved_url_select",
                on_change=_on_select_saved_url,
                help="Selecciona una URL guardada para rellenar automáticamente el campo inferior.",
            )
        with del_col:
            selected_saved = st.session_state.get("cfg_saved_url_select", "__manual__")
            st.markdown("<div style='height: 1.72rem;'></div>", unsafe_allow_html=True)
            st.button(
                "🗑️",
                key="cfg_del_saved_url_btn",
                disabled=(selected_saved == "__manual__"),
                help="Eliminar la URL seleccionada de tus guardadas",
                use_container_width=True,
                on_click=_on_delete_saved_url,
                args=(cfg, config_path, user),
            )

    url_col, save_url_col = st.columns([4.6, 1.4])
    with url_col:
        st.text_input(
            "Dirección Web o Host Base de la API:",
            key="cfg_target_url",
            placeholder="http://127.0.0.1:8000/qa-sandbox",
            help="URL base (HTTP o HTTPS) usada para resolver rutas relativas de los contratos API y ejecutar auditorías.",
        )
    with save_url_col:
        st.markdown("<div style='height: 1.72rem;'></div>", unsafe_allow_html=True)
        st.button(
            "⭐ Guardar URL",
            key="cfg_save_url_btn",
            use_container_width=True,
            help="Guarda esta dirección en tu lista rápida sin perder el resto del formulario.",
            on_click=_on_save_current_url,
            args=(cfg, config_path, user),
        )

    url_fb = st.session_state.pop("cfg_url_feedback", None)
    if url_fb:
        fb_level, fb_msg = url_fb
        if fb_level == "success":
            st.success(fb_msg)
        elif fb_level == "warning":
            st.warning(fb_msg)
        else:
            st.info(fb_msg)

    st.markdown("##### 📑 Contratos API")
    st.caption(
        "Configura endpoints con cualquier método HTTP, el código HTTP esperado "
        "(ej. `200`, `201`, `204`), los campos JSON requeridos (soporta rutas anidadas como `data.id`) y el payload JSON opcional."
    )
    edited_api_df = st.data_editor(
        st.session_state["cfg_api_df"],
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        key="cfg_api_editor",
        column_config={
            "method": st.column_config.SelectboxColumn(
                "Método",
                options=CONTRACT_METHODS,
                default="GET",
                required=True,
                width="small",
                help="Verbo HTTP a ejecutar contra el endpoint.",
            ),
            "endpoint": st.column_config.TextColumn(
                "Endpoint",
                help="Ruta relativa (ej. /api/users) o URL completa (ej. https://api.empresa.com/v1/users)",
                width="medium",
            ),
            "expected_status": st.column_config.NumberColumn(
                "HTTP Esperado",
                min_value=100,
                max_value=599,
                step=1,
                default=200,
                format="%d",
                width="small",
                help="Código de estado HTTP esperado (200, 201, 204, etc.).",
            ),
            "required_fields": st.column_config.TextColumn(
                "Campos Requeridos",
                help="Claves esperadas separadas por coma (ej. id, data.nombre, email). Dejar vacío en respuestas sin cuerpo (204).",
                width="medium",
            ),
            "payload": st.column_config.TextColumn(
                "Payload JSON (Opcional)",
                help='Cuerpo JSON para POST/PUT/PATCH (ej. {"nombre": "Prueba QA", "activo": true}).',
                width="medium",
            ),
        },
    )

    st.markdown("##### 🐘 Base de Datos (PostgreSQL)")
    st.text_input(
        "Ruta / Endpoint de Verificación DB:",
        key="cfg_db_endpoint",
        placeholder="/qa-sandbox/api/db-check",
        help="Si se deja vacío, se guardará {} y el reporte marcará la prueba DB como SKIPPED.",
    )
    st.caption("💡 Para auditorías de APIs o portales externos sin acceso a base de datos, deja vacío el endpoint de DB.")

    st.markdown("---")
    st.markdown("##### 🔐 Autenticación (Token / API Backend / Interfaz)")
    auth_active = st.toggle("Habilitar autenticación para las pruebas", key="cfg_auth_enabled")

    if auth_active:
        selected_mode = st.selectbox(
            "Modalidad de Autenticación:",
            options=AUTH_MODE_KEYS,
            format_func=lambda k: AUTH_MODE_OPTIONS[k],
            key="cfg_auth_mode",
            help="Selecciona autenticación por Token/API para backends sin login web, o Formulario Web para interfaces HTML.",
        )

        if selected_mode == "bearer_token":
            st.text_input(
                "Token de Acceso (Bearer / Sanctum / JWT):",
                key="cfg_auth_token",
                type="password",
                placeholder="eyJhbGciOiJIUzI1NiIsInR5cCI6...",
                help="Se enviará automáticamente en el encabezado HTTP de cada contrato API.",
            )
            c1, c2 = st.columns(2)
            with c1:
                st.text_input("Nombre del Header:", key="cfg_auth_header_name", placeholder="Authorization")
            with c2:
                st.text_input(
                    "Prefijo del Token:",
                    key="cfg_auth_token_prefix",
                    placeholder="Bearer",
                    help="Usualmente 'Bearer'. Déjalo vacío si el backend espera el token sin prefijo.",
                )

        elif selected_mode == "api_login":
            st.caption(
                "Realiza primero una petición al endpoint de autenticación de tu API, extrae el token de la respuesta JSON "
                "y lo inyecta automáticamente en todos los contratos configurados."
            )
            c1, c2 = st.columns([3, 1])
            with c1:
                st.text_input(
                    "URL / Ruta del Endpoint de Login API:",
                    key="cfg_auth_url",
                    placeholder="/api/login o https://api.empresa.com/v1/auth/login",
                )
            with c2:
                st.selectbox("Método Login:", options=["POST", "PUT", "GET"], key="cfg_auth_login_method")

            st.text_area(
                "Cuerpo JSON de Credenciales (login_payload):",
                key="cfg_auth_login_payload",
                height=110,
                help='JSON que espera el endpoint de login (ej. {"email": "qa@vit.gob.ve", "password": "secret"}).',
            )
            c3, c4, c5 = st.columns(3)
            with c3:
                st.text_input(
                    "Ruta del Token en JSON (Opcional):",
                    key="cfg_auth_token_path",
                    placeholder="token, access_token o data.token",
                    help="Si se deja vacío se intenta autodetectar (token, access_token, plainTextToken, data.token...).",
                )
            with c4:
                st.text_input("Header Destino:", key="cfg_auth_header_name", placeholder="Authorization")
            with c5:
                st.text_input("Prefijo:", key="cfg_auth_token_prefix", placeholder="Bearer")

        elif selected_mode == "api_key":
            c1, c2 = st.columns(2)
            with c1:
                st.text_input(
                    "Nombre del Header API Key:",
                    key="cfg_auth_api_key_header",
                    placeholder="X-API-Key",
                )
            with c2:
                st.text_input(
                    "Valor de la API Key:",
                    key="cfg_auth_token",
                    type="password",
                    placeholder="sk_live_...",
                )

        elif selected_mode == "basic":
            c1, c2 = st.columns(2)
            with c1:
                st.text_input("Usuario (Basic Auth):", key="cfg_auth_user", placeholder="api_user")
            with c2:
                st.text_input("Contraseña (Basic Auth):", key="cfg_auth_pass", type="password")

        else:
            ca1, ca2 = st.columns(2)
            with ca1:
                st.text_input("URL de Login:", key="cfg_auth_url", placeholder="http://127.0.0.1:8000/login")
                st.text_input("Selector de Usuario (CSS):", key="cfg_auth_user_sel", placeholder="#email")
                st.text_input("Usuario / Credencial:", key="cfg_auth_user", placeholder="admin@vit.gob.ve")
            with ca2:
                st.text_input("Selector de Contraseña (CSS):", key="cfg_auth_pass_sel", placeholder="#password")
                st.text_input("Selector Botón Submit (CSS):", key="cfg_auth_submit_sel", placeholder="button[type='submit']")
                st.text_input("Contraseña:", key="cfg_auth_pass", type="password")

    payload, validation_errors = _build_payload(edited_api_df)

    if validation_errors:
        for err in validation_errors:
            st.error(f"⚠️ {err}")

    if auth_active:
        if st.button("🧪 Test de autenticación", key="cfg_auth_test_btn", use_container_width=True):
            with st.spinner("Probando conexión de autenticación..."):
                ok, cmd_label, log_text = run_auth_connection_test(payload)
                st.session_state["cfg_auth_test_result"] = (ok, cmd_label, log_text)

        if "cfg_auth_test_result" in st.session_state:
            ok, cmd_label, log_text = st.session_state["cfg_auth_test_result"]
            if ok:
                st.success("✅ Prueba de autenticación completada sin problemas.")
            else:
                st.error("❌ La prueba de autenticación falló. Revisa la salida de la terminal:")
            st.markdown(
                f'<div class="vit-terminal-header">'
                f'<div class="terminal-dots"><span class="dot dot-red"></span><span class="dot dot-yellow"></span><span class="dot dot-green"></span></div>'
                f'<span>consola-qa@vit-lab:~$ {cmd_label}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
            st.code(log_text, language="bash")

    with st.expander("👁️ Ver archivo JSON generado (`qa.config.json`)"):
        st.code(json.dumps(payload, indent=4, ensure_ascii=False), language="json")

    b_col1, b_col2 = st.columns(2)
    with b_col1:
        if st.button("💾 Guardar Configuración", type="primary", use_container_width=True, disabled=bool(validation_errors)):
            try:
                save_config_to_file(payload, config_path, user=user)
                st.success(f"✅ Configuración guardada en tu espacio aislado ({scope_label})")
                st.rerun()
            except Exception as e:
                st.error(f"Error al guardar: {str(e)}")

    with b_col2:
        if st.button("🚀 Guardar y Ejecutar Auditoría", use_container_width=True, disabled=bool(validation_errors)):
            try:
                save_config_to_file(payload, config_path, user=user)
                active_url = payload["target_url"]
                st.info(f"⏳ Ejecutando evaluador general contra `{active_url}`...")
                res = subprocess.run(
                    [sys.executable, "generate_qa_report.py", active_url],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    env=workspace_env,
                )
                if res.returncode == 0:
                    st.success("✅ Auditoría ejecutada con éxito.")
                    st.text_area("Consola de Salida", res.stdout, height=180)
                    st.rerun()
                else:
                    st.error("❌ Fallo durante la ejecución:")
                    st.text_area("Detalle de Errores", res.stderr, height=180)
            except Exception as e:
                st.error(f"Error durante el proceso: {str(e)}")
