import os
import sys
import json
import base64
import subprocess
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from datetime import datetime
from admin_panel import render_admin_panel
from auth_manager import (
    authenticate_user,
    build_workspace_env,
    count_users,
    create_session,
    get_db_status,
    get_user_workspace,
    is_public_registration_allowed,
    load_user_config,
    register_user,
    revoke_session,
    save_user_config,
    validate_session,
)
from config_editor import render_config_editor

# 1. Configuración de página y estilos institucionales VIT
logo_path = "assets/vit_logo.png"
st.set_page_config(
    page_title="Suite de Control de Calidad | VIT - Venezolana de Industria Tecnológica",
    page_icon=logo_path if os.path.exists(logo_path) else "🖥️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==============================================================================
# AUTENTICACIÓN MULTIUSUARIO Y GESTIÓN DE SESIÓN AISLADA
# ==============================================================================

def _resolve_authenticated_user():
    session_token = st.session_state.get("auth_session_token") or st.query_params.get("session")
    if session_token:
        user = validate_session(str(session_token))
        if user:
            st.session_state["auth_session_token"] = str(session_token)
            st.session_state["auth_user"] = user
            if st.query_params.get("session") != str(session_token):
                st.query_params["session"] = str(session_token)
            return user
        st.session_state.pop("auth_session_token", None)
        st.session_state.pop("auth_user", None)
        st.query_params.pop("session", None)
    return None


current_user = _resolve_authenticated_user()
active_config = load_user_config(current_user["id"], current_user["username"]) if current_user else None

if current_user is not None:
    if st.session_state.get("dark_mode_synced_user") != current_user["username"]:
        if isinstance(active_config, dict) and "dark_mode" in active_config:
            st.session_state["vit_dark_mode"] = bool(active_config.get("dark_mode", False))
        elif "vit_dark_mode" not in st.session_state:
            st.session_state["vit_dark_mode"] = str(st.query_params.get("theme", "")).lower() == "dark"
        st.session_state["dark_mode_synced_user"] = current_user["username"]
elif "vit_dark_mode" not in st.session_state:
    st.session_state["vit_dark_mode"] = str(st.query_params.get("theme", "")).lower() == "dark"


def _sync_theme_query_param():
    is_dark = bool(st.session_state.get("vit_dark_mode", False))
    if is_dark:
        st.query_params["theme"] = "dark"
    else:
        st.query_params.pop("theme", None)
    user_obj = st.session_state.get("auth_user")
    if user_obj:
        cfg_obj = load_user_config(user_obj["id"], user_obj["username"])
        if isinstance(cfg_obj, dict) and cfg_obj.get("dark_mode") != is_dark:
            updated_cfg = dict(cfg_obj)
            updated_cfg["dark_mode"] = is_dark
            save_user_config(user_obj["id"], user_obj["username"], updated_cfg)


_sync_theme_query_param()

# Cargar estilos base y modo oscuro si está activado
css_file = "assets/vit_theme.css"
if os.path.exists(css_file):
    with open(css_file, "r", encoding="utf-8") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

if st.session_state["vit_dark_mode"] and os.path.exists("assets/vit_dark_theme.css"):
    with open("assets/vit_dark_theme.css", "r", encoding="utf-8") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

def get_base64_image(image_path):
    if os.path.exists(image_path):
        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode()
    return ""

# Siempre usar el logo original (gris) ya que el badge del logo tiene fondo blanco en ambos temas
vit_logo_b64 = get_base64_image(logo_path)
active_logo_b64 = vit_logo_b64


def _logout_current_user():
    token = st.session_state.get("auth_session_token") or st.query_params.get("session")
    if token:
        revoke_session(str(token))
    for k in ("auth_session_token", "auth_user", "cfg_synced", "cfg_synced_user", "cfg_api_editor", "show_admin_panel", "dark_mode_synced_user"):
        st.session_state.pop(k, None)
    st.query_params.pop("session", None)
    st.rerun()


def _render_login_gate():
    db_info = get_db_status()
    is_first_run = count_users() == 0

    with st.sidebar:
        st.markdown(f"""
        <div class="vit-sidebar-header">
            <div class="vit-sidebar-logo-box">
                <img src="data:image/png;base64,{active_logo_b64}" alt="Logo Oficial VIT" style="height: 34px; width: auto; object-fit: contain;" />
            </div>
            <div class="title">Estación Central de Control</div>
            <div class="desc">Acceso Multiusuario Aislado</div>
        </div>
        """, unsafe_allow_html=True)

        st.toggle(
            "🌙 Modo Oscuro",
            key="vit_dark_mode",
            on_change=_sync_theme_query_param,
            help="Alternar tema de alto contraste para baja fatiga visual.",
        )

        engine_icon = "🐘" if db_info["engine"] == "postgresql" else "💾"
        st.markdown(f"""
        <div class="vit-sidebar-url-card">
            <span class="vit-url-label">{engine_icon} MOTOR DE USUARIOS:</span><br>
            <code class="vit-url-code">{db_info['detail']}</code>
            <div class="vit-url-hint">Cada analista posee su propio entorno aislado.</div>
        </div>
        """, unsafe_allow_html=True)

    hero_login = (
        f'<div class="vit-hero-card"><div class="vit-hero-left">'
        f'<div class="vit-logo-badge"><img src="data:image/png;base64,{active_logo_b64}" alt="Logo Oficial VIT" class="vit-logo-img" /></div>'
        f'<div class="vit-hero-titles"><h1>Suite Automatizada de Control de Calidad (QA)</h1>'
        f'<div class="subtitle"><span>Acceso Multiusuario con Entorno Aislado por Analista</span>'
        f'<span class="tag-pill">VIT-OS QA v2.5</span><span class="tag-pill">MULTIUSUARIO</span></div></div></div></div>'
    )
    st.markdown(hero_login, unsafe_allow_html=True)

    _, center_col, _ = st.columns([1, 1.5, 1])
    with center_col:
        allow_reg = is_public_registration_allowed()

        def _render_login_form():
            with st.form("vit_login_form", clear_on_submit=False):
                login_user = st.text_input("Usuario", placeholder="ej. jesus.qa")
                login_pass = st.text_input("Contraseña", type="password", placeholder="••••••••")
                submitted = st.form_submit_button("Ingresar a mi espacio QA", type="primary", use_container_width=True)

            if submitted:
                user, err = authenticate_user(login_user, login_pass)
                if err:
                    st.error(f"❌ {err}")
                else:
                    token = create_session(user["id"])
                    st.session_state["auth_session_token"] = token
                    st.session_state["auth_user"] = user
                    st.query_params["session"] = token
                    st.rerun()

        def _render_register_form(btn_label="Crear Cuenta e Ingresar"):
            with st.form("vit_register_form", clear_on_submit=False):
                reg_name = st.text_input("Nombre Completo", placeholder="ej. Jesús Rodríguez")
                reg_user = st.text_input("Nombre de Usuario", placeholder="ej. jesus.qa (sin espacios)")
                reg_email = st.text_input("Correo Corporativo", placeholder="ej. jrodriguez@vit.gob.ve")
                c_p1, c_p2 = st.columns(2)
                with c_p1:
                    reg_pass = st.text_input("Contraseña", type="password", placeholder="Mínimo 6 caracteres")
                with c_p2:
                    reg_pass2 = st.text_input("Confirmar Contraseña", type="password", placeholder="Repite la contraseña")
                reg_submit = st.form_submit_button(btn_label, type="primary", use_container_width=True)

            if reg_submit:
                if reg_pass != reg_pass2:
                    st.error("❌ Las contraseñas no coinciden.")
                else:
                    ok, msg, new_user = register_user(reg_user, reg_name, reg_email, reg_pass)
                    if not ok:
                        st.error(f"❌ {msg}")
                    else:
                        token = create_session(new_user["id"])
                        st.session_state["auth_session_token"] = token
                        st.session_state["auth_user"] = new_user
                        st.query_params["session"] = token
                        st.success(f"✅ {msg}")
                        st.rerun()

        if is_first_run:
            st.info("👋 Primer inicio detectado: crea la cuenta inicial de **Administrador** del sistema QA.")
            _render_register_form("Crear Administrador Inicial e Ingresar")
        elif allow_reg:
            tab_login, tab_register = st.tabs(["🔐 Iniciar Sesión", "📝 Crear Cuenta"])
            with tab_login:
                _render_login_form()
            with tab_register:
                _render_register_form()
        else:
            st.markdown("##### 🔐 Iniciar Sesión")
            _render_login_form()
            st.caption("🛡️ Registro público deshabilitado. Si necesitas una cuenta, solicítala al Administrador QA.")

    st.stop()


if not current_user:
    _render_login_gate()

# 2. Carga de configuración y workspace aislado del usuario autenticado
workspace = get_user_workspace(current_user["username"])
workspace_env = build_workspace_env(workspace)
if active_config is None:
    active_config = load_user_config(current_user["id"], current_user["username"])
target_url = active_config.get("target_url", "http://127.0.0.1:8000/qa-sandbox")
db_info = get_db_status()

# 3. Cintillo institucional y Hero Banner


hero_html = (
    f'<div class="vit-hero-card"><div class="vit-hero-left">'
    f'<div class="vit-logo-badge"><img src="data:image/png;base64,{active_logo_b64}" alt="Logo Oficial VIT" class="vit-logo-img" /></div>'
    f'<div class="vit-hero-titles"><h1>Suite Automatizada de Control de Calidad (QA)</h1>'
    f'<div class="subtitle"><span>Ecosistema de Verificación y Certificación de Software</span>'
    f'<span class="tag-pill">VIT-OS QA v2.5</span><span class="tag-pill">NORMA WCAG 2.1 AA</span></div></div></div></div>'
)
st.markdown(hero_html, unsafe_allow_html=True)

# 4. Barra Lateral Informativa con Sesión de Usuario y Selector de Tema
with st.sidebar:
    st.markdown(f"""
    <div class="vit-sidebar-header">
        <div class="vit-sidebar-logo-box">
            <img src="data:image/png;base64,{active_logo_b64}" alt="Logo Oficial VIT" style="height: 34px; width: auto; object-fit: contain;" />
        </div>
        <div class="title">Estación Central de Control</div>
        <div class="desc">Centro de Testing y Validación de Calidad</div>
    </div>
    """, unsafe_allow_html=True)

    role_badge = "ADMIN" if current_user["role"] == "admin" else "ANALISTA QA"
    engine_icon = "🐘" if db_info["engine"] == "postgresql" else "💾"
    st.markdown(f"""
    <div class="vit-sidebar-url-card">
        <span class="vit-url-label">👤 SESIÓN ACTIVA ({role_badge}):</span><br>
        <strong style="font-size: 0.88rem;">{current_user['full_name']}</strong><br>
        <code class="vit-url-code">@{current_user['username']}</code>
        <div class="vit-url-hint">{engine_icon} {db_info['detail']}</div>
    </div>
    """, unsafe_allow_html=True)

    if st.button("🚪 Cerrar Sesión", use_container_width=True):
        _logout_current_user()

    st.toggle(
        "🌙 Modo Oscuro",
        key="vit_dark_mode",
        on_change=_sync_theme_query_param,
        help="Alternar tema de alto contraste para baja fatiga visual.",
    )

    st.markdown(f"""
    <div class="vit-sidebar-url-card">
        <span class="vit-url-label">🎯 URL ACTIVA AUDITADA:</span><br>
        <code class="vit-url-code">{target_url}</code>
        <div class="vit-url-hint">Espacio aislado: <code>user_workspaces/{current_user['username']}/</code></div>
    </div>
    """, unsafe_allow_html=True)

    if current_user.get("role") == "admin":
        st.markdown("<div style='margin-top: 1.5rem;'></div>", unsafe_allow_html=True)
        in_admin = bool(st.session_state.get("show_admin_panel", False))
        admin_btn_label = "← Volver a Utilidades QA" if in_admin else "🛡️ Administración"
        if st.button(admin_btn_label, key="sidebar_admin_nav_btn", use_container_width=True):
            st.session_state["show_admin_panel"] = not in_admin
            st.rerun()

# 5. Carga Dinámica de Reporte JSON y Telemetría (aislado por usuario)
report_path = workspace["report_path"]
report = {}
if os.path.exists(report_path):
    try:
        with open(report_path, "r", encoding="utf-8") as f:
            report = json.load(f)
    except Exception:
        report = {}

resumen = report.get("resumen_ejecucion", {})
backend = report.get("integracion_backend", {})
fallos = report.get("fallos_accesibilidad", [])

pact_info = backend.get("contrato_api_pact", {})
pact_estado = pact_info.get("estado", "N/A")
pact_resultados = pact_info.get("resultados", [])
pg_estado = backend.get("integracion_postgresql", {}).get("estado", "N/A")
dom_auditados = resumen.get("elementos_dom_auditados", 0)
fallos_count = resumen.get("elementos_fail_o_warning", 0)

pact_class = "kpi-badge-pass" if pact_estado == "PASS" else ("kpi-badge-fail" if pact_estado == "FAIL" else "kpi-badge-info")
if pact_resultados:
    pact_ok = pact_info.get("aprobados", sum(1 for r in pact_resultados if r.get("estado") == "PASS"))
    pact_tot = pact_info.get("total_evaluados", len(pact_resultados))
    pact_text = f"{pact_ok}/{pact_tot} CONFORMES" if pact_estado == "PASS" else f"{pact_ok}/{pact_tot} CONFORMES (FAIL)"
else:
    pact_text = "CONFORME (PASS)" if pact_estado == "PASS" else ("NO CONFORME" if pact_estado == "FAIL" else pact_estado)
pact_bar = "#15803D" if pact_estado == "PASS" else ("#C8102E" if pact_estado == "FAIL" else "#94A3B8")

pg_class = "kpi-badge-pass" if pg_estado == "PASS" else ("kpi-badge-fail" if pg_estado == "FAIL" else "kpi-badge-info")
pg_text = "CONECTADO (PASS)" if pg_estado == "PASS" else ("FALLIDO" if pg_estado == "FAIL" else pg_estado)
pg_bar = "#15803D" if pg_estado == "PASS" else ("#C8102E" if pg_estado == "FAIL" else "#94A3B8")

fallos_class = "kpi-badge-pass" if fallos_count == 0 else "kpi-badge-warning"
fallos_text = "0 DESVIACIONES" if fallos_count == 0 else f"{fallos_count} HALLAZGOS"
fallos_bar = "#15803D" if fallos_count == 0 else "#B45309"

kpi_html = (
    f'<div class="kpi-container">'
    f'<div class="kpi-card"><div class="kpi-card-top-bar" style="background-color: {pact_bar};"></div>'
    f'<div class="kpi-title"><span>Contrato API (Pact)</span><span>📑</span></div>'
    f'<div class="kpi-value">{pact_estado}</div><span class="kpi-status-badge {pact_class}">{pact_text}</span>'
    f'<div class="kpi-desc">Validación de firmas y esquemas JSON</div></div>'
    f'<div class="kpi-card"><div class="kpi-card-top-bar" style="background-color: {pg_bar};"></div>'
    f'<div class="kpi-title"><span>Motor PostgreSQL</span><span>🐘</span></div>'
    f'<div class="kpi-value">{pg_estado}</div><span class="kpi-status-badge {pg_class}">{pg_text}</span>'
    f'<div class="kpi-desc">Conexión activa e inyección sintética</div></div>'
    f'<div class="kpi-card"><div class="kpi-card-top-bar" style="background-color: #1D4ED8;"></div>'
    f'<div class="kpi-title"><span>Elementos Auditados</span><span>🔍</span></div>'
    f'<div class="kpi-value">{dom_auditados}</div><span class="kpi-status-badge kpi-badge-info">SUPERFICIE DOM</span>'
    f'<div class="kpi-desc">Nodos inspeccionados con Playwright</div></div>'
    f'<div class="kpi-card"><div class="kpi-card-top-bar" style="background-color: {fallos_bar};"></div>'
    f'<div class="kpi-title"><span>Observaciones / Fallos</span><span>⚠️</span></div>'
    f'<div class="kpi-value">{fallos_count}</div><span class="kpi-status-badge {fallos_class}">{fallos_text}</span>'
    f'<div class="kpi-desc">Criterios WCAG 2.1 y modularidad</div></div></div>'
)
st.markdown(kpi_html, unsafe_allow_html=True)

# 6. Pestañas de Navegación (o Panel de Administración desde la barra lateral)
SHOW_MODULES_TAB = False
is_admin = current_user.get("role") == "admin"

if is_admin and st.session_state.get("show_admin_panel", False):
    if st.button("← Volver a Herramientas QA", key="main_back_from_admin"):
        st.session_state["show_admin_panel"] = False
        st.rerun()
    render_admin_panel(current_user)
else:
    tab_labels = []
    if SHOW_MODULES_TAB:
        tab_labels.append("🚀 Módulos de Ejecución de Pruebas")
    tab_labels.extend([
        "🎨 Auditoría WCAG 2.1 y Evidencias Visuales",
        "📄 Reportes",
        "⚙️ Configuración",
    ])

    rendered_tabs = dict(zip(tab_labels, st.tabs(tab_labels)))
    tab_control = rendered_tabs.get("🚀 Módulos de Ejecución de Pruebas")
    tab_wcag = rendered_tabs["🎨 Auditoría WCAG 2.1 y Evidencias Visuales"]
    tab_reports = rendered_tabs["📄 Reportes"]
    tab_config = rendered_tabs["⚙️ Configuración"]

    def render_terminal_header(cmd_title):
        st.markdown(f"""
        <div class="vit-terminal-header">
            <div class="terminal-dots"><span class="dot dot-red"></span><span class="dot dot-yellow"></span><span class="dot dot-green"></span></div>
            <span>consola-qa@vit-lab:~$ {cmd_title}</span>
        </div>
        """, unsafe_allow_html=True)

    def render_section_card(title, desc):
        is_dark = st.session_state.get("vit_dark_mode", False)
        bg = "#131E32" if is_dark else "#E8EEF5"
        border = "#1E293B" if is_dark else "#C4D0DF"
        t_color = "#F8FAFC" if is_dark else "#0B2545"
        d_color = "#94A3B8" if is_dark else "#475569"
        st.markdown(f"""
        <div class="vit-section-card" style="background-color: {bg} !important; border: 1px solid {border} !important; border-radius: 8px; padding: 14px 18px; margin-bottom: 16px;">
            <div class="vit-section-title" style="color: {t_color} !important; font-weight: 700; font-size: 0.95rem;">{title}</div>
            <div class="vit-section-desc" style="color: {d_color} !important; font-size: 0.8rem; margin-top: 2px;">{desc}</div>
        </div>
        """, unsafe_allow_html=True)

    # TAB 1: Lanzador Modular de Pruebas
    if tab_control is not None:
        with tab_control:
            render_section_card(
                "Ejecución Automatizada de Módulos",
                "Dispara verificaciones modulares contra el ecosistema objetivo en tiempo real:"
            )
            col_a, col_b, col_c = st.columns(3)
            if col_a.button("▶️ Ejecutar Contratos API", use_container_width=True):
                render_terminal_header("pytest tests/contract/ -v --tb=short")
                with st.spinner(f"Validando contratos API de @{current_user['username']}..."):
                    res = subprocess.run(
                        [sys.executable, "-m", "pytest", "tests/contract/", "-v", "--tb=short"],
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        env=workspace_env,
                    )
                    st.success("✅ Validación de Contratos API Finalizada") if res.returncode == 0 else st.error("❌ Fallo en Contratos API")
                    st.code((res.stdout or "") + "\n" + (res.stderr or ""), language="bash")

            if col_b.button("▶️ Ejecutar Integración DB (PostgreSQL)", use_container_width=True):
                render_terminal_header("pytest tests/integration/ -v -s --tb=short")
                with st.spinner("Verificando integración DB configurada..."):
                    res = subprocess.run(
                        [sys.executable, "-m", "pytest", "tests/integration/", "-v", "-s", "--tb=short"],
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        env=workspace_env,
                    )
                    st.success("✅ Integración DB Verificada") if res.returncode == 0 else st.error("❌ Error en Integración DB")
                    st.code((res.stdout or "") + "\n" + (res.stderr or ""), language="bash")

            if col_c.button("▶️ Auditar Accesibilidad (WCAG 2.1)", use_container_width=True):
                render_terminal_header(f"python wcag_audits/audit_consolidated.py {target_url}")
                with st.spinner(f"Inspeccionando DOM con Playwright ({target_url})..."):
                    res = subprocess.run(
                        [sys.executable, "wcag_audits/audit_consolidated.py", target_url],
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        env=workspace_env,
                    )
                    st.success("✅ Auditoría WCAG Finalizada") if res.returncode == 0 else st.error("❌ Error al auditar la URL objetivo")
                    st.code((res.stdout or "") + "\n" + (res.stderr or ""), language="text")

    # TAB 2: Auditoría WCAG y Evidencias
    with tab_wcag:
        render_section_card(
            "Análisis de Accesibilidad Web (WCAG 2.1 AA) e Inspección Cromática",
            "Inspección cromática, semántica accesible y mantenibilidad sobre la URL activa."
        )
        if not report:
            st.info("ℹ️ Aún no has ejecutado una auditoría consolidada en tu espacio de trabajo. Ve a **📄 Reportes** o **⚙️ Configuración** para ejecutar tu primer dictamen.")
        elif fallos:
            st.markdown("##### ⚠️ Hallazgos Detectados en el DOM:")
            df_fallos = pd.DataFrame(fallos)
            cols_mostrar = [c for c in ["criterio", "elemento", "ratio_medido", "ratio_requerido", "estado", "severidad", "sugerencia"] if c in df_fallos.columns]
            st.dataframe(df_fallos[cols_mostrar], use_container_width=True)
        else:
            st.success("🎉 Conformidad Total: No se registran fallos de accesibilidad.")

        st.markdown("---")
        col_chart1, col_chart2 = st.columns([2, 1])
        pass_count = resumen.get("elementos_pass", 0)
        fail_count = resumen.get("elementos_fail_o_warning", 0)
        total_dom = resumen.get("elementos_dom_auditados", 0)

        with col_chart1:
            st.markdown("##### 📊 Distribución de Nodos Evaluados")
            df_sum = pd.DataFrame({"Resultado": ["PASS (Conformes)", "FAIL / WARNING"], "Elementos": [pass_count, fail_count]})
            st.bar_chart(df_sum.set_index("Resultado"), color=["#0B2545"])

        with col_chart2:
            st.markdown("##### 🎯 Dictamen de Cumplimiento")
            if not report:
                cumplimiento_str = "N/A"
                st_color = "#64748B"
                st_text = "SIN AUDITORÍA PREVIA"
            else:
                cumplimiento = round((pass_count / max(1, total_dom)) * 100, 1)
                cumplimiento_str = f"{cumplimiento}%"
                st_color = "#15803D" if cumplimiento >= 80 else ("#B45309" if cumplimiento >= 60 else "#C8102E")
                st_text = "NIVEL DE CALIDAD ÓPTIMO" if cumplimiento >= 80 else "REQUIERE CORRECCIÓN"
            st.markdown(f"""
            <div class="vit-compliance-card">
                <div class="vit-compliance-label">Conformidad Estimada DOM</div>
                <div class="vit-compliance-value" style="color: {st_color};">{cumplimiento_str}</div>
                <div style="display: inline-block; background: {st_color}15; color: {st_color}; border: 1px solid {st_color}40; padding: 4px 10px; border-radius: 6px; font-size: 0.72rem; font-weight: 700;">{st_text}</div>
                <div class="vit-compliance-criteria">Criterios evaluados: WCAG 1.1.1, 1.3.1, 1.4.3, 4.1.2 y Modularidad.</div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("---")
        st.markdown("##### 🖼️ Evidencias Fotográficas de la Interfaz (Playwright Engine)")
        SHOW_NATIVE_SCREENSHOT_BTN = False
        if SHOW_NATIVE_SCREENSHOT_BTN and st.button("📸 Capturar Pantalla Nativa en Tiempo Real", use_container_width=True):
            with st.spinner(f"Disparando navegador Playwright para {target_url}..."):
                res = subprocess.run(
                    [sys.executable, "take_screenshot.py", target_url],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    env=workspace_env,
                )
                if res.returncode == 0:
                    st.success("✅ Evidencia fotográfica actualizada.")
                    st.rerun()
                else:
                    st.error(f"❌ Error al capturar pantalla: {res.stderr or res.stdout}")

        col_ant, col_des = st.columns(2)
        path_ant = os.path.join(workspace["screenshots_dir"], "1_antes_faker.png")
        path_des = os.path.join(workspace["screenshots_dir"], "2_despues_faker.png")
        path_nat = os.path.join(workspace["screenshots_dir"], "vista_principal_nativa.png")
        with col_ant:
            if os.path.exists(path_ant):
                st.markdown('<div class="vit-evidence-card"><span class="vit-evidence-badge">EVIDENCIA #1 • ESTADO INICIAL</span></div>', unsafe_allow_html=True)
                st.image(path_ant, caption="1. Estado Inicial del Formulario", use_container_width=True)
        with col_des:
            if os.path.exists(path_des):
                st.markdown('<div class="vit-evidence-card"><span class="vit-evidence-badge">EVIDENCIA #2 • TRAS INYECCIÓN FAKER</span></div>', unsafe_allow_html=True)
                st.image(path_des, caption="2. Estado Posterior tras Faker", use_container_width=True)
        if os.path.exists(path_nat):
            st.markdown('<div class="vit-evidence-card"><span class="vit-evidence-badge">CAPTURA NATIVA EN TIEMPO REAL</span></div>', unsafe_allow_html=True)
            st.image(path_nat, caption=f"Captura nativa ({target_url})", use_container_width=True)

    # TAB 3: Reportes Consolidados
    with tab_reports:
        render_section_card(
            "Auditoría Consolidada",
            "Generación del expediente técnico general sobre la URL activa definida en qa.config.json."
        )
        col_run, col_down = st.columns([2, 1])
        with col_run:
            st.markdown(f"##### ⚙️ Escaneo General Dinámico (`{target_url}`)")
            if st.button("📊 Ejecutar Dictamen Completo para URL Objetivo", use_container_width=True):
                render_terminal_header(f"python generate_qa_report.py {target_url}")
                with st.spinner(f"Auditando `{target_url}`..."):
                    res = subprocess.run(
                        [sys.executable, "generate_qa_report.py", target_url],
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        env=workspace_env,
                    )
                    if res.returncode == 0:
                        st.success("¡Dictamen consolidado generado con éxito!")
                        st.text_area("Telemetría de Ejecución (stdout)", res.stdout, height=220)
                        st.rerun()
                    else:
                        st.error("❌ Error en la auditoría general:")
                        st.text_area("Registro de Fallos (stderr)", res.stderr, height=220)

        with col_down:
            st.markdown("##### 📥 Exportación Oficial")
            json_bytes = json.dumps(report if report else {"info": "Sin datos"}, indent=4, ensure_ascii=False).encode("utf-8")
            st.download_button(
                label="📥 Descargar Dictamen Técnico JSON",
                data=json_bytes,
                file_name=f"dictamen_qa_vit_{current_user['username']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                mime="application/json",
                use_container_width=True
            )
            show_report_json = st.toggle(
                "👁️ Ver JSON en pantalla",
                key="reports_show_inline",
                help="Muestra el JSON completo del dictamen actual sin necesidad de descargarlo.",
            )

        if show_report_json:
            st.markdown("---")
            st.markdown("##### 🧾 JSON Completo del Dictamen")
            if not report:
                st.info("ℹ️ Aún no hay un reporte generado en tu espacio. Pulsa **📊 Ejecutar Dictamen Completo para URL Objetivo** para generar uno.")
            else:
                st.code(json.dumps(report, indent=4, ensure_ascii=False), language="json")

        if pact_resultados:
            st.markdown("---")
            st.markdown("##### 📑 Detalle por Endpoint de Contratos API")
            df_pact = pd.DataFrame([
                {
                    "Método": r.get("metodo", "GET"),
                    "Endpoint": r.get("endpoint") or r.get("ruta", ""),
                    "Estado": r.get("estado", "N/A"),
                    "HTTP": (
                        f"{r.get('http_status')} (esp. {r.get('http_esperado', 200)})"
                        if r.get("http_status") is not None
                        else "ERR"
                    ),
                    "Campos Faltantes": ", ".join(r.get("campos_faltantes", [])) or "Ninguno",
                    "Detalle": r.get("razon", ""),
                }
                for r in pact_resultados
            ])
            st.dataframe(df_pact, use_container_width=True, hide_index=True)

    # TAB 4: Configuración Dinámica Unificada (aislada por usuario)
    with tab_config:
        render_config_editor(
            config_path=workspace["config_path"],
            user=current_user,
            workspace_env=workspace_env,
        )

# 7. Pie de Página Institucional (VIT)
footer_html = (
    '<div class="vit-footer"><div class="vit-footer-grid"><div>'
    '<div class="vit-footer-title">VENEZOLANA DE INDUSTRIA TECNOLÓGICA, C.A. (VIT)</div>'
    '<div><strong>RIF:</strong> G-20006767-4 • Adscrita al Ministerio del Poder Popular para Industrias y Producción Nacional</div>'
    '<div><strong>Sede:</strong> Punto Fijo, Estado Falcón, Venezuela.</div></div>'
    '<div style="text-align: right;"><div class="vit-footer-subtitle">Ecosistema QA / QC</div>'
    '<div>Gerencia de Desarrollo & Control de Calidad</div>'
    '<div class="vit-footer-slogan">"Innovación y soberanía con talento venezolano"</div>'
    '</div></div></div>'
)
st.markdown(footer_html, unsafe_allow_html=True)

# 8. Anclaje del editor flotante de celdas (st.data_editor / #portal) al desplazar la página
components.html(
    """
    <script>
    (function () {
        const win = window.parent;
        const doc = win && win.document;
        if (!doc || win.__vitGridOverlaySyncInstalled) return;
        win.__vitGridOverlaySyncInstalled = true;

        let activeState = null;

        function findActiveOverlay() {
            const portal = doc.getElementById("portal");
            if (!portal) return null;
            return portal.querySelector(".gdg-style") || portal.firstElementChild;
        }

        function findOwningTable(overlay) {
            const ovRect = overlay.getBoundingClientRect();
            const cx = ovRect.left + Math.min(20, ovRect.width / 2);
            const cy = ovRect.top + Math.min(16, ovRect.height / 2);
            const tables = Array.from(doc.querySelectorAll('[data-testid="stDataFrame"]'));
            let best = null;
            let bestDist = Infinity;

            for (const tbl of tables) {
                const r = tbl.getBoundingClientRect();
                if (r.width === 0 || r.height === 0) continue;
                if (cx >= r.left - 40 && cx <= r.right + 40 && cy >= r.top - 40 && cy <= r.bottom + 40) {
                    return tbl;
                }
                const dist = Math.hypot(
                    Math.max(r.left - cx, 0, cx - r.right),
                    Math.max(r.top - cy, 0, cy - r.bottom)
                );
                if (dist < bestDist) {
                    bestDist = dist;
                    best = tbl;
                }
            }
            return best;
        }

        function getOverlayPosSignature(overlay) {
            const st = overlay.style;
            const vars = [];
            for (let i = 0; i < st.length; i++) {
                const prop = st[i];
                if (prop.startsWith("--") || prop === "top" || prop === "left") {
                    vars.push(prop + ":" + st.getPropertyValue(prop));
                }
            }
            return vars.join(";");
        }

        function bindOverlayIfNeeded() {
            const overlay = findActiveOverlay();
            if (!overlay) {
                activeState = null;
                return;
            }
            const posSig = getOverlayPosSignature(overlay);
            if (activeState && activeState.overlay === overlay && activeState.posSig === posSig) {
                return;
            }
            overlay.style.transform = "";
            overlay.style.visibility = "";
            overlay.style.pointerEvents = "";

            const table = findOwningTable(overlay);
            if (!table) {
                activeState = null;
                return;
            }
            const tRect = table.getBoundingClientRect();
            const oRect = overlay.getBoundingClientRect();
            activeState = {
                overlay,
                posSig,
                table,
                tableTop0: tRect.top,
                tableLeft0: tRect.left,
                overlayTop0: oRect.top,
            };
        }

        function syncPosition(evt) {
            if (!activeState) {
                bindOverlayIfNeeded();
                if (!activeState) return;
            }
            if (!doc.contains(activeState.overlay) || !doc.contains(activeState.table)) {
                activeState = null;
                return;
            }
            if (evt && evt.target && evt.target.nodeType === 1) {
                const portal = doc.getElementById("portal");
                if (portal && portal.contains(evt.target)) return;
            }

            const tRect = activeState.table.getBoundingClientRect();
            const dx = tRect.left - activeState.tableLeft0;
            const dy = tRect.top - activeState.tableTop0;
            activeState.overlay.style.transform = `translate3d(${dx}px, ${dy}px, 0)`;

            const header = doc.querySelector('[data-testid="stHeader"]');
            const minTop = header ? header.getBoundingClientRect().bottom : 0;
            const effectiveTop = activeState.overlayTop0 + dy;
            const outOfView =
                effectiveTop < Math.max(minTop, tRect.top - 4) ||
                effectiveTop > Math.min(win.innerHeight, tRect.bottom + 4);

            activeState.overlay.style.visibility = outOfView ? "hidden" : "";
            activeState.overlay.style.pointerEvents = outOfView ? "none" : "";
        }

        const observer = new MutationObserver(() => {
            bindOverlayIfNeeded();
        });
        observer.observe(doc.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["style"] });

        doc.addEventListener("scroll", syncPosition, { capture: true, passive: true });
        win.addEventListener("resize", syncPosition, { passive: true });
    })();
    </script>
    """,
    height=0,
    width=0,
)
