import os
import sys
import json
import base64
import subprocess
import pandas as pd
import streamlit as st
from datetime import datetime
from config_editor import render_config_editor, load_json_config

# 1. Configuración de página y estilos institucionales VIT
logo_path = "assets/vit_logo.png"
st.set_page_config(
    page_title="Suite de Control de Calidad | VIT - Venezolana de Industria Tecnológica",
    page_icon=logo_path if os.path.exists(logo_path) else "🖥️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Inicializar modo oscuro como predeterminado (persiste en session_state)
if "vit_dark_mode" not in st.session_state:
    st.session_state["vit_dark_mode"] = True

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

# 2. Carga de configuración activa como ÚNICA fuente de verdad
active_config = load_json_config("qa.config.json")
target_url = active_config.get("target_url", "http://127.0.0.1:8000/qa-sandbox")

# 3. Cintillo institucional y Hero Banner
cintillo_html = (
    '<div class="vit-cintillo-wrapper"><div class="vit-cintillo-tricolor">'
    '<span class="tri-yellow"></span><span class="tri-blue"></span><span class="tri-red"></span></div>'
    '<div class="vit-cintillo-body"><div class="entity-badge">'
    '<span>REPÚBLICA BOLIVARIANA DE VENEZUELA</span><span>•</span>'
    '<span>MINISTERIO DEL PODER POPULAR PARA INDUSTRIAS Y PRODUCCIÓN NACIONAL</span><span>•</span>'
    '<strong class="vit-entity-name">VENEZOLANA DE INDUSTRIA TECNOLÓGICA, C.A.</strong></div>'
    '<div class="soberania-tag">INDUSTRIA & SOBERANÍA TECNOLÓGICA</div></div></div>'
)
st.markdown(cintillo_html, unsafe_allow_html=True)

hero_html = (
    f'<div class="vit-hero-card"><div class="vit-hero-left">'
    f'<div class="vit-logo-badge"><img src="data:image/png;base64,{active_logo_b64}" alt="Logo Oficial VIT" class="vit-logo-img" /></div>'
    f'<div class="vit-hero-titles"><h1>Suite Automatizada de Aseguramiento de Calidad (QA)</h1>'
    f'<div class="subtitle"><span>Ecosistema de Verificación y Certificación de Software</span>'
    f'<span class="tag-pill">VIT-OS QA v2.5</span><span class="tag-pill">NORMA WCAG 2.1 AA</span></div></div></div>'
    f'<div class="vit-hero-right"><div class="vit-system-pill"><span class="pulse-indicator"></span>'
    f'<span>ESTACIÓN DE AUDITORÍA ACTIVA</span></div>'
    f'<div class="vit-hero-meta">Planta Paraguaná • ZONFIPCA</div></div></div>'
)
st.markdown(hero_html, unsafe_allow_html=True)

# 4. Barra Lateral Informativa con Selector de Tema
with st.sidebar:
    st.markdown(f"""
    <div class="vit-sidebar-header">
        <div class="vit-sidebar-logo-box">
            <img src="data:image/png;base64,{active_logo_b64}" alt="Logo Oficial VIT" style="height: 34px; width: auto; object-fit: contain;" />
        </div>
        <div class="title">Estación Central de Control</div>
        <div class="desc">Centro de Inspección y Validación de Calidad</div>
    </div>
    """, unsafe_allow_html=True)

    st.toggle("🌙 Modo Oscuro", key="vit_dark_mode", help="Alternar tema de alto contraste para baja fatiga visual.")

    st.markdown(f"""
    <div class="vit-sidebar-url-card">
        <span class="vit-url-label">🎯 URL ACTIVA AUDITADA:</span><br>
        <code class="vit-url-code">{target_url}</code>
        <div class="vit-url-hint">Configurada en <code>qa.config.json</code></div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("""
    <div class="vit-sidebar-specs">
        <div class="vit-specs-title">📋 FICHA DE LABORATORIO</div>
        <div class="spec-row"><span class="spec-label">Empresa:</span><span class="spec-val">VIT, C.A.</span></div>
        <div class="spec-row"><span class="spec-label">RIF:</span><span class="spec-val">G-20006767-4</span></div>
        <div class="spec-row"><span class="spec-label">Ubicación:</span><span class="spec-val">Punto Fijo, Falcón</span></div>
        <div class="spec-row"><span class="spec-label">Framework:</span><span class="spec-val">Laravel 11</span></div>
        <div class="spec-row"><span class="spec-label">Motor DB:</span><span class="spec-val">PostgreSQL</span></div>
        <div class="spec-row"><span class="spec-label">E2E Engine:</span><span class="spec-val">Playwright</span></div>
        <div class="spec-row"><span class="spec-label">Contratos API:</span><span class="spec-val">Pact v4.1</span></div>
    </div>
    """, unsafe_allow_html=True)

# 5. Carga Dinámica de Reporte JSON y Telemetría
report_path = "reports/reporte_qa.json"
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

pact_estado = backend.get("contrato_api_pact", {}).get("estado", "N/A")
pg_estado = backend.get("integracion_postgresql", {}).get("estado", "N/A")
dom_auditados = resumen.get("elementos_dom_auditados", 0)
fallos_count = resumen.get("elementos_fail_o_warning", 0)

pact_class = "kpi-badge-pass" if pact_estado == "PASS" else ("kpi-badge-fail" if pact_estado == "FAIL" else "kpi-badge-info")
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

# 6. Pestañas de Navegación
tab_control, tab_wcag, tab_reports, tab_config = st.tabs([
    "🚀 Módulos de Ejecución de Pruebas",
    "🎨 Auditoría WCAG 2.1 y Evidencias Visuales",
    "📄 Dictámenes Técnicos y Reportes Consolidados",
    "⚙️ Configuración"
])

def render_terminal_header(cmd_title):
    st.markdown(f"""
    <div class="vit-terminal-header">
        <div class="terminal-dots"><span class="dot dot-red"></span><span class="dot dot-yellow"></span><span class="dot dot-green"></span></div>
        <span>consola-qa@vit-lab:~$ {cmd_title}</span>
    </div>
    """, unsafe_allow_html=True)

# TAB 1: Lanzador Modular de Pruebas
with tab_control:
    st.markdown("""
    <div class="vit-section-card">
        <div class="vit-section-title">Ejecución Automatizada de Baterías de Verificación</div>
        <div class="vit-section-desc">Dispara verificaciones modulares contra el ecosistema objetivo en tiempo real:</div>
    </div>
    """, unsafe_allow_html=True)
    col_a, col_b, col_c = st.columns(3)
    if col_a.button("▶️ Ejecutar Contratos API (Pact)", use_container_width=True):
        render_terminal_header("pytest tests/contract/")
        with st.spinner("Iniciando Mock Server Pact y validando contratos JSON..."):
            res = subprocess.run([sys.executable, "-m", "pytest", "tests/contract/"], capture_output=True, text=True)
            st.success("✅ Validación de Contrato Finalizada") if res.returncode == 0 else st.error("❌ Fallo en Contrato")
            st.code(res.stdout + "\n" + res.stderr, language="bash")

    if col_b.button("▶️ Ejecutar Integración DB (PostgreSQL)", use_container_width=True):
        render_terminal_header("pytest tests/integration/ -s")
        with st.spinner("Verificando persistencia en PostgreSQL con datos sintéticos..."):
            res = subprocess.run([sys.executable, "-m", "pytest", "tests/integration/", "-s"], capture_output=True, text=True)
            st.success("✅ Persistencia Verificada") if res.returncode == 0 else st.error("❌ Error DB")
            st.code(res.stdout + "\n" + res.stderr, language="bash")

    if col_c.button("▶️ Auditar Accesibilidad (WCAG 2.1)", use_container_width=True):
        render_terminal_header("python wcag_audits/audit_consolidated.py")
        with st.spinner("Inspeccionando DOM con Playwright..."):
            res = subprocess.run([sys.executable, "wcag_audits/audit_consolidated.py"], capture_output=True, text=True)
            st.info("Auditoría Finalizada")
            st.code(res.stdout + "\n" + res.stderr, language="text")

# TAB 2: Auditoría WCAG y Evidencias
with tab_wcag:
    st.markdown("""
    <div class="vit-section-card">
        <div class="vit-section-title">Análisis de Accesibilidad Web (WCAG 2.1 AA) e Inspección Cromática</div>
        <div class="vit-section-desc">Inspección cromática, semántica accesible y mantenibilidad sobre la URL activa.</div>
    </div>
    """, unsafe_allow_html=True)
    if fallos:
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
        cumplimiento = round((pass_count / max(1, total_dom)) * 100, 1)
        st_color = "#15803D" if cumplimiento >= 80 else ("#B45309" if cumplimiento >= 60 else "#C8102E")
        st_text = "NIVEL DE CALIDAD ÓPTIMO" if cumplimiento >= 80 else "REQUIERE CORRECCIÓN"
        st.markdown(f"""
        <div class="vit-compliance-card">
            <div class="vit-compliance-label">Conformidad Estimada DOM</div>
            <div class="vit-compliance-value" style="color: {st_color};">{cumplimiento}%</div>
            <div style="display: inline-block; background: {st_color}15; color: {st_color}; border: 1px solid {st_color}40; padding: 4px 10px; border-radius: 6px; font-size: 0.72rem; font-weight: 700;">{st_text}</div>
            <div class="vit-compliance-criteria">Criterios evaluados: WCAG 1.1.1, 1.3.1, 1.4.3, 4.1.2 y Modularidad.</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("##### 🖼️ Evidencias Fotográficas de la Interfaz (Playwright Engine)")
    if st.button("📸 Capturar Pantalla Nativa en Tiempo Real", use_container_width=True):
        with st.spinner(f"Disparando navegador Playwright para {target_url}..."):
            res = subprocess.run([sys.executable, "take_screenshot.py", target_url], capture_output=True, text=True)
            st.success("Evidencia fotográfica actualizada.") if res.returncode == 0 else st.error(f"Error: {res.stderr}")
            st.rerun()

    col_ant, col_des = st.columns(2)
    path_ant, path_des = "tests/screenshots/1_antes_faker.png", "tests/screenshots/2_despues_faker.png"
    with col_ant:
        if os.path.exists(path_ant):
            st.markdown('<div class="vit-evidence-card"><span class="vit-evidence-badge">EVIDENCIA #1 • ESTADO INICIAL</span></div>', unsafe_allow_html=True)
            st.image(path_ant, caption="1. Estado Inicial del Formulario", use_container_width=True)
    with col_des:
        if os.path.exists(path_des):
            st.markdown('<div class="vit-evidence-card"><span class="vit-evidence-badge">EVIDENCIA #2 • TRAS INYECCIÓN FAKER</span></div>', unsafe_allow_html=True)
            st.image(path_des, caption="2. Estado Posterior tras Faker", use_container_width=True)

# TAB 3: Reportes Consolidados
with tab_reports:
    st.markdown("""
    <div class="vit-section-card">
        <div class="vit-section-title">Dictámenes Técnicos y Auditoría Consolidada</div>
        <div class="vit-section-desc">Generación del expediente técnico general sobre la URL activa definida en qa.config.json.</div>
    </div>
    """, unsafe_allow_html=True)
    col_run, col_down = st.columns([2, 1])
    with col_run:
        st.markdown(f"##### ⚙️ Escaneo General Dinámico (`{target_url}`)")
        if st.button("📊 Ejecutar Dictamen Completo para URL Objetivo", use_container_width=True):
            render_terminal_header(f"python generate_qa_report.py {target_url}")
            with st.spinner(f"Auditando `{target_url}`..."):
                res = subprocess.run([sys.executable, "generate_qa_report.py", target_url], capture_output=True, text=True)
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
            file_name=f"dictamen_qa_vit_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json",
            use_container_width=True
        )

# TAB 4: Configuración Dinámica Unificada (qa.config.json)
with tab_config:
    render_config_editor()

# 7. Pie de Página Institucional (VIT)
footer_html = (
    '<div class="vit-footer"><div class="vit-footer-grid"><div>'
    '<div class="vit-footer-title">VENEZOLANA DE INDUSTRIA TECNOLÓGICA, C.A. (VIT)</div>'
    '<div><strong>RIF:</strong> G-20006767-4 • Adscrita al Ministerio del Poder Popular para Industrias y Producción Nacional</div>'
    '<div><strong>Sede:</strong> Zona Franca Industrial (ZONFIPCA), Punto Fijo, Estado Falcón, Venezuela.</div></div>'
    '<div style="text-align: right;"><div class="vit-footer-subtitle">Ecosistema QA / QC</div>'
    '<div>Gerencia de Desarrollo & Control de Calidad</div>'
    '<div class="vit-footer-slogan">"Innovación y soberanía con talento venezolano"</div>'
    '</div></div></div>'
)
st.markdown(footer_html, unsafe_allow_html=True)
