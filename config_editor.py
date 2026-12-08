import os
import sys
import json
import subprocess
import pandas as pd
import streamlit as st

CONFIG_PATH_DEFAULT = "qa.config.json"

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
                ep = str(item.get("endpoint", "") or "").strip()
                rf = item.get("required_fields", [])
                if isinstance(rf, list):
                    rf_str = ", ".join(str(f).strip() for f in rf if str(f).strip())
                else:
                    rf_str = str(rf or "").strip()
                if ep or rf_str:
                    rows.append({"endpoint": ep, "required_fields": rf_str})
    return pd.DataFrame(rows, columns=["endpoint", "required_fields"])


def _init_state(cfg):
    apis = cfg.get("api_contracts", [])
    auth_cfg = cfg.get("auth", {})
    creds = auth_cfg.get("credentials", {})

    st.session_state["cfg_target_url"] = cfg.get("target_url", "http://127.0.0.1:8000/qa-sandbox")
    st.session_state["cfg_api_df"] = _contracts_to_df(apis)
    st.session_state["cfg_db_endpoint"] = cfg.get("db_check", {}).get("endpoint", "")
    st.session_state["cfg_auth_enabled"] = bool(auth_cfg.get("enabled", False))
    st.session_state["cfg_auth_url"] = auth_cfg.get("login_url", "")
    st.session_state["cfg_auth_user_sel"] = auth_cfg.get("username_selector", "")
    st.session_state["cfg_auth_pass_sel"] = auth_cfg.get("password_selector", "")
    st.session_state["cfg_auth_submit_sel"] = auth_cfg.get("submit_selector", "")
    st.session_state["cfg_auth_user"] = creds.get("user", "")
    st.session_state["cfg_auth_pass"] = creds.get("pass", "")
    st.session_state["cfg_synced"] = True


def _serialize_api_contracts(edited_df):
    api_list = []
    if edited_df is None or edited_df.empty:
        return api_list
    for _, row in edited_df.iterrows():
        raw_ep = row.get("endpoint")
        raw_flds = row.get("required_fields")
        ep = "" if pd.isna(raw_ep) else str(raw_ep).strip()
        flds = "" if pd.isna(raw_flds) else str(raw_flds).strip()
        if not ep:
            continue
        api_list.append({
            "endpoint": ep,
            "required_fields": [f.strip() for f in flds.split(",") if f.strip()]
        })
    return api_list


def _build_payload(edited_api_df=None):
    url_val = st.session_state.get("cfg_target_url", "").strip()
    if not url_val:
        url_val = "http://127.0.0.1:8000/qa-sandbox"

    api_list = _serialize_api_contracts(edited_api_df)

    db_ep = st.session_state.get("cfg_db_endpoint", "").strip()
    db_dict = {"endpoint": db_ep} if db_ep else {}

    auth_on = st.session_state.get("cfg_auth_enabled", False)
    if auth_on:
        auth_dict = {
            "enabled": True,
            "login_url": st.session_state.get("cfg_auth_url", "").strip(),
            "username_selector": st.session_state.get("cfg_auth_user_sel", "").strip(),
            "password_selector": st.session_state.get("cfg_auth_pass_sel", "").strip(),
            "submit_selector": st.session_state.get("cfg_auth_submit_sel", "").strip(),
            "credentials": {
                "user": st.session_state.get("cfg_auth_user", "").strip(),
                "pass": st.session_state.get("cfg_auth_pass", "").strip()
            }
        }
    else:
        auth_dict = {"enabled": False}

    return {
        "target_url": url_val,
        "api_contracts": api_list,
        "db_check": db_dict,
        "auth": auth_dict
    }

def save_config_to_file(payload, path=CONFIG_PATH_DEFAULT):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=4, ensure_ascii=False)
    st.session_state.pop("cfg_synced", None)
    st.session_state.pop("cfg_api_editor", None)

def render_config_editor(config_path=CONFIG_PATH_DEFAULT):
    cfg = load_json_config(config_path)
    if "cfg_synced" not in st.session_state:
        _init_state(cfg)

    is_dark = st.session_state.get("vit_dark_mode", True)
    card_bg = "#131E32" if is_dark else "#E8EEF5"
    card_border = "#1E293B" if is_dark else "#C4D0DF"
    title_color = "#F8FAFC" if is_dark else "#0B2545"
    desc_color = "#94A3B8" if is_dark else "#475569"

    st.markdown(f"""
    <div class="vit-section-card" style="background-color: {card_bg} !important; border: 1px solid {card_border} !important; border-radius: 8px; padding: 14px 18px; margin-bottom: 16px;">
        <div class="vit-section-title" style="color: {title_color} !important; font-weight: 700; font-size: 0.95rem;">⚙️ Configuración Unificada del Entorno de Auditoría (qa.config.json)</div>
        <div class="vit-section-desc" style="color: {desc_color} !important; font-size: 0.8rem; margin-top: 2px;">
            Define en un solo flujo la URL objetivo a inspeccionar y las directivas de contratos de API, base de datos y autenticación.
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("##### 🌐 URL Objetivo a Auditar")
    st.text_input(
        "Dirección Web o Endpoint Principal:",
        key="cfg_target_url",
        placeholder="http://127.0.0.1:8000/qa-sandbox",
        help="URL completa (HTTP o HTTPS) sobre la que se ejecutarán las pruebas y capturas de pantalla."
    )

    st.markdown("##### 📑 Contratos API (Pact)")
    st.caption("Agrega o edita uno o varios endpoints a validar. Las filas con `endpoint` vacío se ignoran; si no hay filas válidas se guardará `[]` (`SKIPPED`).")
    edited_api_df = st.data_editor(
        st.session_state["cfg_api_df"],
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        key="cfg_api_editor",
        column_config={
            "endpoint": st.column_config.TextColumn(
                "endpoint",
                help="Ruta relativa o URL del endpoint (ej. /qa-sandbox/api/users/1)",
                width="medium"
            ),
            "required_fields": st.column_config.TextColumn(
                "required_fields",
                help="Campos esperados separados por coma (ej. id, nombre, email)",
                width="large"
            ),
        },
    )

    st.markdown("##### 🐘 Base de Datos (PostgreSQL)")
    st.text_input(
        "Ruta / Endpoint de Verificación DB:",
        key="cfg_db_endpoint",
        placeholder="/qa-sandbox/api/db-check",
        help="Si se deja vacío, se guardará {} y el reporte marcará la prueba DB como SKIPPED."
    )
    st.caption("💡 Para auditorías de portales externos sin acceso a base de datos, deja vacíos los contratos de API y el endpoint de DB.")

    st.markdown("---")
    st.markdown("##### 🔐 Autenticación Automática Previa (Opcional)")
    auth_active = st.toggle("Habilitar inicio de sesión antes de auditar", key="cfg_auth_enabled")

    if auth_active:
        ca1, ca2 = st.columns(2)
        with ca1:
            st.text_input("URL de Login:", key="cfg_auth_url", placeholder="http://127.0.0.1:8000/login")
            st.text_input("Selector de Usuario (CSS):", key="cfg_auth_user_sel", placeholder="#email")
            st.text_input("Usuario / Credencial:", key="cfg_auth_user", placeholder="admin@vit.gob.ve")
        with ca2:
            st.text_input("Selector de Contraseña (CSS):", key="cfg_auth_pass_sel", placeholder="#password")
            st.text_input("Selector Botón Submit (CSS):", key="cfg_auth_submit_sel", placeholder="button[type='submit']")
            st.text_input("Contraseña:", key="cfg_auth_pass", type="password")

    payload = _build_payload(edited_api_df)

    with st.expander("👁️ Ver archivo JSON generado (`qa.config.json`)"):
        st.code(json.dumps(payload, indent=4, ensure_ascii=False), language="json")

    b_col1, b_col2 = st.columns(2)
    with b_col1:
        if st.button("💾 Guardar Configuración", type="primary", use_container_width=True):
            try:
                save_config_to_file(payload, config_path)
                st.success("✅ Configuración guardada exitosamente en qa.config.json")
                st.rerun()
            except Exception as e:
                st.error(f"Error al guardar: {str(e)}")

    with b_col2:
        if st.button("🚀 Guardar y Ejecutar Auditoría", use_container_width=True):
            try:
                save_config_to_file(payload, config_path)
                active_url = payload["target_url"]
                st.info(f"⏳ Ejecutando evaluador general contra `{active_url}`...")
                res = subprocess.run([sys.executable, "generate_qa_report.py", active_url], capture_output=True, text=True)
                if res.returncode == 0:
                    st.success("✅ Auditoría ejecutada con éxito.")
                    st.text_area("Consola de Salida", res.stdout, height=180)
                    st.rerun()
                else:
                    st.error("❌ Fallo durante la ejecución:")
                    st.text_area("Detalle de Errores", res.stderr, height=180)
            except Exception as e:
                st.error(f"Error durante el proceso: {str(e)}")
