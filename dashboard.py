import os
import sys
import json
import base64
import subprocess
import pandas as pd
import streamlit as st
from datetime import datetime

# ==============================================================================
# 1. CONFIGURACIÓN GENERAL DE LA PÁGINA
# ==============================================================================
logo_path = "assets/vit_logo.png"

st.set_page_config(
    page_title="Suite de Control de Calidad | VIT - Venezolana de Industria Tecnológica",
    page_icon=logo_path if os.path.exists(logo_path) else "🖥️",
    layout="wide",
    initial_sidebar_state="expanded"
)

def get_base64_image(image_path):
    if os.path.exists(image_path):
        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode()
    return ""

vit_logo_b64 = get_base64_image(logo_path)

# ==============================================================================
# 2. SISTEMA DE DISEÑO INSTITUCIONAL VIT (CSS CORPORATIVO)
# ==============================================================================
st.markdown("""
<style>
    /* Google Fonts */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500;700&display=swap');

    :root {
        --vit-red: #C8102E;
        --vit-red-dark: #9B0D23;
        --vit-red-light: #FFEBEE;
        --vit-navy: #0B2545;
        --vit-navy-light: #133D73;
        --vit-navy-dark: #061527;
        --vit-blue: #1D4ED8;
        --vit-gray-bg: #F8FAFC;
        --vit-card-bg: #FFFFFF;
        --vit-card-border: #E2E8F0;
        --vit-text-main: #0F172A;
        --vit-text-muted: #64748B;
        --vit-green: #15803D;
        --vit-green-light: #DCFCE7;
        --vit-amber: #B45309;
        --vit-amber-light: #FEF3C7;
    }

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        color: var(--vit-text-main);
    }

    /* Reducir espacio superior en el contenedor principal */
    .block-container {
        padding-top: 1.2rem;
        padding-bottom: 3rem;
        max-width: 1400px;
    }

    /* --- CINTILLO INSTITUCIONAL OFICIAL --- */
    .vit-cintillo-wrapper {
        background-color: #FFFFFF;
        border: 1px solid var(--vit-card-border);
        border-radius: 8px;
        overflow: hidden;
        margin-bottom: 1.2rem;
        box-shadow: 0 1px 3px rgba(0,0,0,0.04);
    }

    .vit-cintillo-tricolor {
        display: flex;
        height: 4px;
        width: 100%;
    }

    .tri-yellow { background-color: #F4C430; flex: 2; height: 100%; }
    .tri-blue   { background-color: #00247D; flex: 1; height: 100%; }
    .tri-red    { background-color: #CE1126; flex: 1; height: 100%; }

    .vit-cintillo-body {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 6px 16px;
        background: linear-gradient(90deg, #FFFFFF 0%, #F8FAFC 100%);
        font-size: 0.75rem;
        font-weight: 600;
        letter-spacing: 0.5px;
        color: #475569;
    }

    .vit-cintillo-body .entity-badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
    }

    .vit-cintillo-body .soberania-tag {
        background-color: var(--vit-red-light);
        color: var(--vit-red-dark);
        padding: 2px 8px;
        border-radius: 4px;
        font-size: 0.7rem;
        font-weight: 700;
        border: 1px solid rgba(200, 16, 46, 0.2);
    }

    /* --- HERO BANNER CORPORATIVO VIT --- */
    .vit-hero-card {
        background: linear-gradient(135deg, #0B2545 0%, #133D73 60%, #061527 100%);
        border-radius: 12px;
        padding: 24px 28px;
        color: #FFFFFF;
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 1.5rem;
        box-shadow: 0 10px 25px -5px rgba(11, 37, 69, 0.25);
        border-left: 6px solid var(--vit-red);
        position: relative;
        overflow: hidden;
    }

    .vit-hero-card::after {
        content: "";
        position: absolute;
        right: -40px;
        top: -40px;
        width: 220px;
        height: 220px;
        background: radial-gradient(circle, rgba(200, 16, 46, 0.2) 0%, rgba(255,255,255,0) 70%);
        pointer-events: none;
    }

    .vit-hero-left {
        display: flex;
        align-items: center;
        gap: 20px;
    }

    .vit-logo-badge {
        background: #FFFFFF;
        padding: 8px 14px;
        border-radius: 10px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.15);
        display: flex;
        align-items: center;
        justify-content: center;
        border: 1px solid rgba(226, 232, 240, 0.8);
    }

    .vit-logo-img {
        height: 46px;
        width: auto;
        max-width: 150px;
        object-fit: contain;
        display: block;
    }

    .vit-hero-titles h1 {
        margin: 0;
        font-size: 1.55rem;
        font-weight: 800;
        color: #FFFFFF;
        letter-spacing: -0.5px;
        line-height: 1.2;
    }

    .vit-hero-titles .subtitle {
        margin-top: 4px;
        font-size: 0.88rem;
        color: #94A3B8;
        font-weight: 500;
        display: flex;
        align-items: center;
        gap: 8px;
    }

    .vit-hero-titles .subtitle span.tag-pill {
        background: rgba(255,255,255,0.15);
        color: #F1F5F9;
        padding: 1px 7px;
        border-radius: 4px;
        font-size: 0.72rem;
        font-family: 'JetBrains Mono', monospace;
    }

    .vit-hero-right {
        text-align: right;
        display: flex;
        flex-direction: column;
        align-items: flex-end;
        gap: 8px;
    }

    .vit-system-pill {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background: rgba(16, 185, 129, 0.15);
        color: #34D399;
        border: 1px solid rgba(16, 185, 129, 0.3);
        padding: 5px 12px;
        border-radius: 9999px;
        font-size: 0.75rem;
        font-weight: 600;
        letter-spacing: 0.5px;
    }

    .vit-system-pill .pulse-indicator {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background-color: #34D399;
        box-shadow: 0 0 0 rgba(52, 211, 153, 0.4);
        animation: pulseGreen 2s infinite;
    }

    @keyframes pulseGreen {
        0% { box-shadow: 0 0 0 0 rgba(52, 211, 153, 0.7); }
        70% { box-shadow: 0 0 0 8px rgba(52, 211, 153, 0); }
        100% { box-shadow: 0 0 0 0 rgba(52, 211, 153, 0); }
    }

    .vit-hero-meta {
        font-size: 0.75rem;
        color: #CBD5E1;
        font-family: 'JetBrains Mono', monospace;
    }

    /* --- SIDEBAR CORPORATIVO VIT --- */
    section[data-testid="stSidebar"] {
        background: #F8FAFC !important;
        border-right: 1px solid var(--vit-card-border);
    }

    .vit-sidebar-header {
        background: linear-gradient(180deg, #FFFFFF 0%, #F1F5F9 100%);
        border: 1px solid var(--vit-card-border);
        border-radius: 10px;
        padding: 14px;
        margin-bottom: 16px;
        text-align: center;
        border-top: 4px solid var(--vit-red);
    }

    .vit-sidebar-header .title {
        font-size: 0.95rem;
        font-weight: 800;
        color: var(--vit-navy);
        letter-spacing: -0.3px;
        margin-top: 6px;
    }

    .vit-sidebar-header .desc {
        font-size: 0.72rem;
        color: var(--vit-text-muted);
        margin-top: 2px;
    }

    .vit-sidebar-specs {
        background: #FFFFFF;
        border: 1px solid var(--vit-card-border);
        border-radius: 8px;
        padding: 12px;
        font-size: 0.75rem;
        color: #334155;
        margin-top: 14px;
    }

    .vit-sidebar-specs .spec-row {
        display: flex;
        justify-content: space-between;
        padding: 4px 0;
        border-bottom: 1px dashed #E2E8F0;
    }

    .vit-sidebar-specs .spec-row:last-child {
        border-bottom: none;
    }

    .vit-sidebar-specs .spec-label {
        font-weight: 600;
        color: #64748B;
    }

    .vit-sidebar-specs .spec-val {
        font-weight: 700;
        color: var(--vit-navy);
        font-family: 'JetBrains Mono', monospace;
    }

    /* --- TARJETAS KPI / TELEMETRÍA QA --- */
    .kpi-container {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 16px;
        margin-bottom: 1.5rem;
    }

    .kpi-card {
        background: #FFFFFF;
        border: 1px solid var(--vit-card-border);
        border-radius: 10px;
        padding: 16px 18px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.02);
        position: relative;
        overflow: hidden;
        transition: transform 0.2s ease, box-shadow 0.2s ease;
    }

    .kpi-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 12px rgba(11, 37, 69, 0.08);
    }

    .kpi-card-top-bar {
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 3px;
    }

    .kpi-title {
        font-size: 0.78rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        color: var(--vit-text-muted);
        margin-bottom: 8px;
        display: flex;
        align-items: center;
        justify-content: space-between;
    }

    .kpi-value {
        font-size: 1.65rem;
        font-weight: 800;
        color: var(--vit-navy);
        line-height: 1.1;
        margin-bottom: 6px;
        font-family: 'JetBrains Mono', monospace;
    }

    .kpi-status-badge {
        display: inline-flex;
        align-items: center;
        gap: 5px;
        padding: 3px 8px;
        border-radius: 6px;
        font-size: 0.72rem;
        font-weight: 700;
    }

    .kpi-badge-pass {
        background-color: var(--vit-green-light);
        color: var(--vit-green);
        border: 1px solid rgba(21, 128, 61, 0.2);
    }

    .kpi-badge-fail {
        background-color: var(--vit-red-light);
        color: var(--vit-red);
        border: 1px solid rgba(200, 16, 46, 0.25);
    }

    .kpi-badge-info {
        background-color: #EFF6FF;
        color: var(--vit-blue);
        border: 1px solid rgba(29, 78, 216, 0.2);
    }

    .kpi-badge-warning {
        background-color: var(--vit-amber-light);
        color: var(--vit-amber);
        border: 1px solid rgba(180, 83, 9, 0.2);
    }

    .kpi-desc {
        font-size: 0.72rem;
        color: #94A3B8;
        margin-top: 4px;
    }

    /* --- PESTAÑAS CORPORATIVAS ST.TABS --- */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background-color: #EDF2F7;
        padding: 6px;
        border-radius: 8px;
        border: 1px solid #CBD5E1;
    }

    .stTabs [data-baseweb="tab"] {
        height: 42px;
        padding: 0 18px;
        background-color: transparent;
        border-radius: 6px;
        color: #475569;
        font-weight: 600;
        font-size: 0.88rem;
        border: none !important;
        transition: all 0.2s ease;
    }

    .stTabs [data-baseweb="tab"]:hover {
        background-color: rgba(255, 255, 255, 0.6);
        color: var(--vit-navy);
    }

    .stTabs [aria-selected="true"] {
        background-color: #FFFFFF !important;
        color: var(--vit-red) !important;
        box-shadow: 0 2px 4px rgba(0,0,0,0.06);
        font-weight: 700;
    }

    /* --- BOTONES ESTILO INDUSTRIAL VIT --- */
    div.stButton > button:first-child {
        background: linear-gradient(180deg, var(--vit-navy) 0%, var(--vit-navy-dark) 100%) !important;
        color: #FFFFFF !important;
        border: 1px solid #061527 !important;
        border-radius: 6px !important;
        padding: 8px 16px !important;
        font-weight: 600 !important;
        font-size: 0.88rem !important;
        box-shadow: 0 2px 4px rgba(11, 37, 69, 0.15) !important;
        transition: all 0.2s ease !important;
    }

    div.stButton > button:first-child:hover {
        background: linear-gradient(180deg, var(--vit-red) 0%, var(--vit-red-dark) 100%) !important;
        border-color: var(--vit-red-dark) !important;
        box-shadow: 0 4px 8px rgba(200, 16, 46, 0.25) !important;
        transform: translateY(-1px);
        color: #FFFFFF !important;
    }

    div.stButton > button:first-child:active {
        transform: translateY(1px);
    }

    /* Botón de descarga institucional */
    div.stDownloadButton > button:first-child {
        background: linear-gradient(180deg, #15803D 0%, #166534 100%) !important;
        color: #FFFFFF !important;
        border: 1px solid #166534 !important;
        border-radius: 6px !important;
        font-weight: 600 !important;
        box-shadow: 0 2px 4px rgba(21, 128, 61, 0.2) !important;
    }

    div.stDownloadButton > button:first-child:hover {
        background: linear-gradient(180deg, #16a34a 0%, #15803D 100%) !important;
        box-shadow: 0 4px 8px rgba(21, 128, 61, 0.3) !important;
    }

    /* --- VENTANA TERMINAL / CONSOLA VIT-OS --- */
    .vit-terminal-header {
        background: #1E293B;
        padding: 8px 14px;
        border-top-left-radius: 8px;
        border-top-right-radius: 8px;
        display: flex;
        align-items: center;
        gap: 8px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.75rem;
        color: #94A3B8;
        border: 1px solid #334155;
        border-bottom: none;
    }

    .terminal-dots {
        display: flex;
        gap: 6px;
    }

    .dot {
        width: 10px;
        height: 10px;
        border-radius: 50%;
    }

    .dot-red    { background-color: #EF4444; }
    .dot-yellow { background-color: #F59E0B; }
    .dot-green  { background-color: #10B981; }

    /* Estilo de marcos para imágenes de evidencias */
    .vit-evidence-card {
        background: #FFFFFF;
        border: 1px solid var(--vit-card-border);
        border-radius: 8px;
        padding: 10px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.03);
    }

    .vit-evidence-badge {
        display: inline-block;
        background: var(--vit-navy);
        color: #FFFFFF;
        padding: 3px 8px;
        border-radius: 4px;
        font-size: 0.72rem;
        font-weight: 700;
        margin-bottom: 8px;
        font-family: 'JetBrains Mono', monospace;
    }

    /* --- FOOTER INSTITUCIONAL VIT --- */
    .vit-footer {
        margin-top: 3.5rem;
        padding-top: 1.5rem;
        border-top: 2px solid #E2E8F0;
        color: #64748B;
        font-size: 0.78rem;
        line-height: 1.6;
    }

    .vit-footer-grid {
        display: grid;
        grid-template-columns: 2fr 1fr;
        gap: 20px;
    }

    .vit-footer-title {
        color: var(--vit-navy);
        font-weight: 700;
        font-size: 0.85rem;
        margin-bottom: 4px;
    }

    .vit-footer-copy {
        font-size: 0.72rem;
        color: #94A3B8;
        margin-top: 8px;
        border-top: 1px solid #F1F5F9;
        padding-top: 8px;
    }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# 3. CINTILLO INSTITUCIONAL OFICIAL
# ==============================================================================
st.markdown("""
<div class="vit-cintillo-wrapper">
    <div class="vit-cintillo-tricolor">
        <span class="tri-yellow"></span>
        <span class="tri-blue"></span>
        <span class="tri-red"></span>
    </div>
    <div class="vit-cintillo-body">
        <div class="entity-badge">
            <span>REPÚBLICA BOLIVARIANA DE VENEZUELA</span>
            <span>•</span>
            <span>MINISTERIO DEL PODER POPULAR PARA INDUSTRIAS Y PRODUCCIÓN NACIONAL</span>
            <span>•</span>
            <strong style="color: #0B2545;">VENEZOLANA DE INDUSTRIA TECNOLÓGICA, C.A.</strong>
        </div>
        <div class="soberania-tag">
            INDUSTRIA & SOBERANÍA TECNOLÓGICA
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# ==============================================================================
# 4. BANNER HERO CORPORATIVO VIT
# ==============================================================================
st.markdown(f"""
<div class="vit-hero-card">
    <div class="vit-hero-left">
        <div class="vit-logo-badge">
            <img src="data:image/png;base64,{vit_logo_b64}" alt="Logo Oficial VIT" class="vit-logo-img" />
        </div>
        <div class="vit-hero-titles">
            <h1>Suite Automatizada de Aseguramiento de Calidad (QA)</h1>
            <div class="subtitle">
                <span>Ecosistema de Verificación y Certificación de Software</span>
                <span class="tag-pill">VIT-OS QA v2.5</span>
                <span class="tag-pill">NORMA WCAG 2.1 AA</span>
            </div>
        </div>
    </div>
    <div class="vit-hero-right">
        <div class="vit-system-pill">
            <span class="pulse-indicator"></span>
            <span>ESTACIÓN DE AUDITORÍA ACTIVA</span>
        </div>
        <div class="vit-hero-meta">
            Planta Paraguaná • ZONFIPCA
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# ==============================================================================
# 5. BARRA LATERAL (SIDEBAR CORPORATIVO VIT)
# ==============================================================================
with st.sidebar:
    st.markdown(f"""
    <div class="vit-sidebar-header">
        <div style="display: flex; justify-content: center; align-items: center; margin-bottom: 10px; background: #FFFFFF; padding: 6px 12px; border-radius: 8px; border: 1px solid #E2E8F0; box-shadow: 0 1px 3px rgba(0,0,0,0.05);">
            <img src="data:image/png;base64,{vit_logo_b64}" alt="Logo Oficial VIT" style="height: 34px; width: auto; object-fit: contain;" />
        </div>
        <div class="title">Estación Central de Control</div>
        <div class="desc">Centro de Inspección y Validación de Calidad</div>
    </div>
    """, unsafe_allow_html=True)

    st.subheader("⚙️ Configuración del Entorno")

    target_url = st.text_input(
        "URL Objetivo de Auditoría:",
        value="http://127.0.0.1:8000/qa-sandbox",
        help="Dirección HTTP/HTTPS de la aplicación o sandbox a auditar."
    )

    st.markdown(f"""
    <div style="background: #FFFFFF; border: 1px solid #E2E8F0; border-left: 4px solid #1D4ED8; border-radius: 6px; padding: 10px 12px; margin-top: 6px; font-size: 0.8rem;">
        <span style="color: #64748B; font-weight: 600;">ENDPOINT MONITOREADO:</span><br>
        <code style="color: #0B2545; font-size: 0.75rem; word-break: break-all;">{target_url}</code>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("""
    <div class="vit-sidebar-specs">
        <div style="font-weight: 700; color: #0B2545; margin-bottom: 6px; font-size: 0.8rem;">
            📋 FICHA DE LABORATORIO
        </div>
        <div class="spec-row">
            <span class="spec-label">Empresa:</span>
            <span class="spec-val">VIT, C.A.</span>
        </div>
        <div class="spec-row">
            <span class="spec-label">RIF:</span>
            <span class="spec-val">G-20006767-4</span>
        </div>
        <div class="spec-row">
            <span class="spec-label">Ubicación:</span>
            <span class="spec-val">Punto Fijo, Falcón</span>
        </div>
        <div class="spec-row">
            <span class="spec-label">Framework Backend:</span>
            <span class="spec-val">Laravel 11</span>
        </div>
        <div class="spec-row">
            <span class="spec-label">Motor DB:</span>
            <span class="spec-val">PostgreSQL</span>
        </div>
        <div class="spec-row">
            <span class="spec-label">Pruebas E2E:</span>
            <span class="spec-val">Playwright</span>
        </div>
        <div class="spec-row">
            <span class="spec-label">Contratos API:</span>
            <span class="spec-val">Pact v4.1</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

# ==============================================================================
# 6. CARGA DINÁMICA DEL REPORTE TÉCNICO JSON
# ==============================================================================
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

# ==============================================================================
# 7. TELEMETRÍA Y TARJETAS KPI INSTITUCIONALES
# ==============================================================================
pact_estado = backend.get("contrato_api_pact", {}).get("estado", "N/A")
pg_estado = backend.get("integracion_postgresql", {}).get("estado", "N/A")
dom_auditados = resumen.get("elementos_dom_auditados", 0)
fallos_count = resumen.get("elementos_fail_o_warning", 0)

# Helpers de etiquetas para KPIs
pact_class = "kpi-badge-pass" if pact_estado == "PASS" else ("kpi-badge-fail" if pact_estado == "FAIL" else "kpi-badge-info")
pact_badge_text = "CONFORME (PASS)" if pact_estado == "PASS" else ("NO CONFORME" if pact_estado == "FAIL" else "SIN DATOS")
pact_bar_color = "#15803D" if pact_estado == "PASS" else ("#C8102E" if pact_estado == "FAIL" else "#94A3B8")

pg_class = "kpi-badge-pass" if pg_estado == "PASS" else ("kpi-badge-fail" if pg_estado == "FAIL" else "kpi-badge-info")
pg_badge_text = "CONECTADO (PASS)" if pg_estado == "PASS" else ("FALLIDO" if pg_estado == "FAIL" else "SIN DATOS")
pg_bar_color = "#15803D" if pg_estado == "PASS" else ("#C8102E" if pg_estado == "FAIL" else "#94A3B8")

fallos_class = "kpi-badge-pass" if fallos_count == 0 else "kpi-badge-warning"
fallos_badge_text = "0 DESVIACIONES" if fallos_count == 0 else f"{fallos_count} HALLAZGOS"
fallos_bar_color = "#15803D" if fallos_count == 0 else "#B45309"

st.markdown(f"""
<div class="kpi-container">
    <div class="kpi-card">
        <div class="kpi-card-top-bar" style="background-color: {pact_bar_color};"></div>
        <div class="kpi-title">
            <span>Contrato API (Pact)</span>
            <span>📑</span>
        </div>
        <div class="kpi-value">{pact_estado}</div>
        <span class="kpi-status-badge {pact_class}">{pact_badge_text}</span>
        <div class="kpi-desc">Validación de firmas y esquemas JSON</div>
    </div>
    <div class="kpi-card">
        <div class="kpi-card-top-bar" style="background-color: {pg_bar_color};"></div>
        <div class="kpi-title">
            <span>Motor PostgreSQL</span>
            <span>🐘</span>
        </div>
        <div class="kpi-value">{pg_estado}</div>
        <span class="kpi-status-badge {pg_class}">{pg_badge_text}</span>
        <div class="kpi-desc">Conexión activa e inyección sintética</div>
    </div>
    <div class="kpi-card">
        <div class="kpi-card-top-bar" style="background-color: #1D4ED8;"></div>
        <div class="kpi-title">
            <span>Elementos Auditados</span>
            <span>🔍</span>
        </div>
        <div class="kpi-value">{dom_auditados}</div>
        <span class="kpi-status-badge kpi-badge-info">SUPERFICIE DOM</span>
        <div class="kpi-desc">Nodos inspeccionados con Playwright</div>
    </div>
    <div class="kpi-card">
        <div class="kpi-card-top-bar" style="background-color: {fallos_bar_color};"></div>
        <div class="kpi-title">
            <span>Observaciones / Fallos</span>
            <span>⚠️</span>
        </div>
        <div class="kpi-value">{fallos_count}</div>
        <span class="kpi-status-badge {fallos_class}">{fallos_badge_text}</span>
        <div class="kpi-desc">Criterios WCAG 2.1 y modularidad</div>
    </div>
</div>
""", unsafe_allow_html=True)

# ==============================================================================
# 8. PESTAÑAS DE NAVEGACIÓN Y OPERACIONES
# ==============================================================================
tab_control, tab_wcag, tab_reports = st.tabs([
    "🚀 Módulos de Ejecución de Pruebas", 
    "🎨 Auditoría WCAG 2.1 y Evidencias Visuales", 
    "📄 Dictámenes Técnicos y Reportes Consolidados"
])

# ------------------------------------------------------------------------------
# TAB 1: LANZADOR MODULAR DE PRUEBAS
# ------------------------------------------------------------------------------
with tab_control:
    st.markdown("""
    <div style="background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; padding: 14px 18px; margin-bottom: 16px;">
        <div style="font-weight: 700; color: #0B2545; font-size: 0.95rem;">
            Ejecución Automatizada de Baterías de Verificación
        </div>
        <div style="color: #64748B; font-size: 0.8rem; margin-top: 2px;">
            Selecciona el módulo de pruebas que deseas disparar contra el ecosistema en tiempo real:
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    col_a, col_b, col_c = st.columns(3)
    
    if col_a.button("▶️ Ejecutar Contratos API (Pact)", use_container_width=True):
        st.markdown("""
        <div class="vit-terminal-header">
            <div class="terminal-dots">
                <span class="dot dot-red"></span>
                <span class="dot dot-yellow"></span>
                <span class="dot dot-green"></span>
            </div>
            <span>consola-qa@vit-lab:~$ pytest tests/contract/</span>
        </div>
        """, unsafe_allow_html=True)
        with st.spinner("Iniciando Mock Server Pact y validando contratos JSON..."):
            res = subprocess.run([sys.executable, "-m", "pytest", "tests/contract/"], capture_output=True, text=True)
            if res.returncode == 0:
                st.success("✅ Contrato API Validado Exitosamente bajo Estándares VIT")
            else:
                st.error("❌ Fallo en la Validación de Contrato API")
            st.code(res.stdout + "\n" + res.stderr, language="bash")

    if col_b.button("▶️ Ejecutar Integración DB (PostgreSQL)", use_container_width=True):
        st.markdown("""
        <div class="vit-terminal-header">
            <div class="terminal-dots">
                <span class="dot dot-red"></span>
                <span class="dot dot-yellow"></span>
                <span class="dot dot-green"></span>
            </div>
            <span>consola-qa@vit-lab:~$ pytest tests/integration/ -s</span>
        </div>
        """, unsafe_allow_html=True)
        with st.spinner("Verificando persistencia en PostgreSQL con datos sintéticos Faker (es_VE)..."):
            res = subprocess.run([sys.executable, "-m", "pytest", "tests/integration/", "-s"], capture_output=True, text=True)
            if res.returncode == 0:
                st.success("✅ Persistencia y Conexión PostgreSQL Verificadas")
            else:
                st.error("❌ Error en la Consulta de Datos Sintéticos")
            st.code(res.stdout + "\n" + res.stderr, language="bash")

    if col_c.button("▶️ Auditar Accesibilidad (WCAG 2.1)", use_container_width=True):
        st.markdown("""
        <div class="vit-terminal-header">
            <div class="terminal-dots">
                <span class="dot dot-red"></span>
                <span class="dot dot-yellow"></span>
                <span class="dot dot-green"></span>
            </div>
            <span>consola-qa@vit-lab:~$ python wcag_audits/audit_consolidated.py</span>
        </div>
        """, unsafe_allow_html=True)
        with st.spinner("Inspeccionando DOM con Playwright y calculando ratios de contraste..."):
            res = subprocess.run([sys.executable, "wcag_audits/audit_consolidated.py"], capture_output=True, text=True)
            st.info("Auditoría Cromática y de Estructura Finalizada")
            st.code(res.stdout + "\n" + res.stderr, language="text")

# ------------------------------------------------------------------------------
# TAB 2: AUDITORÍA WCAG Y EVIDENCIAS VISUALES
# ------------------------------------------------------------------------------
with tab_wcag:
    st.markdown("""
    <div style="background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; padding: 14px 18px; margin-bottom: 16px;">
        <div style="font-weight: 700; color: #0B2545; font-size: 0.95rem;">
            Análisis de Accesibilidad Web (WCAG 2.1 AA) e Inspección Cromática
        </div>
        <div style="color: #64748B; font-size: 0.8rem; margin-top: 2px;">
            Auditoría de contraste tipográfico, semántica accesible y mantenibilidad de código fuente.
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    if fallos:
        st.markdown("##### ⚠️ Hallazgos Detectados en el DOM:")
        df_fallos = pd.DataFrame(fallos)
        cols_mostrar = [c for c in ["criterio", "elemento", "ratio_medido", "ratio_requerido", "estado", "severidad", "sugerencia"] if c in df_fallos.columns]
        st.dataframe(df_fallos[cols_mostrar], use_container_width=True)
    else:
        st.success("🎉 Conformidad Total: No se registran fallos de accesibilidad en el último reporte cargado.")

    st.markdown("---")
    
    col_chart1, col_chart2 = st.columns([2, 1])
    
    pass_count = resumen.get("elementos_pass", 0)
    fail_count = resumen.get("elementos_fail_o_warning", 0)
    total_dom = resumen.get("elementos_dom_auditados", 0)

    with col_chart1:
        st.markdown("##### 📊 Distribución de Nodos Evaluados")
        df_summary = pd.DataFrame({
            "Resultado": ["PASS (Conformes)", "FAIL / WARNING (Observaciones)"],
            "Elementos": [pass_count, fail_count]
        })
        st.bar_chart(df_summary.set_index("Resultado"), color=["#0B2545"])

    with col_chart2:
        st.markdown("##### 🎯 Dictamen de Cumplimiento")
        cumplimiento = round((pass_count / max(1, total_dom)) * 100, 1)
        
        status_color = "#15803D" if cumplimiento >= 80 else ("#B45309" if cumplimiento >= 60 else "#C8102E")
        status_text = "NIVEL DE CALIDAD ÓPTIMO" if cumplimiento >= 80 else "REQUIERE CORRECCIÓN"
        
        st.markdown(f"""
        <div style="background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; padding: 18px; text-align: center;">
            <div style="font-size: 0.78rem; font-weight: 700; color: #64748B; text-transform: uppercase;">
                Conformidad Estimada DOM
            </div>
            <div style="font-size: 2.5rem; font-weight: 800; color: {status_color}; font-family: 'JetBrains Mono', monospace; margin: 8px 0;">
                {cumplimiento}%
            </div>
            <div style="display: inline-block; background: {status_color}15; color: {status_color}; border: 1px solid {status_color}40; padding: 4px 10px; border-radius: 6px; font-size: 0.72rem; font-weight: 700;">
                {status_text}
            </div>
            <div style="font-size: 0.72rem; color: #94A3B8; margin-top: 10px;">
                Criterios evaluados: WCAG 1.1.1, 1.3.1, 1.4.3, 4.1.2 y Modularidad de Código.
            </div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("##### 🖼️ Evidencias Fotográficas de la Interfaz (Playwright Engine)")
    
    if st.button("📸 Capturar Pantalla Nativa en Tiempo Real", use_container_width=True):
        with st.spinner(f"Disparando navegador headless Playwright para {target_url}..."):
            res = subprocess.run([sys.executable, "take_screenshot.py", target_url], capture_output=True, text=True)
            if res.returncode == 0:
                st.success("Evidencia fotográfica actualizada exitosamente.")
                st.rerun()
            else:
                st.error("Error al generar la captura fotográfica:")
                st.code(res.stderr, language="bash")

    col_antes, col_despues = st.columns(2)
    path_antes = "tests/screenshots/1_antes_faker.png"
    path_despues = "tests/screenshots/2_despues_faker.png"

    with col_antes:
        if os.path.exists(path_antes):
            st.markdown("""
            <div class="vit-evidence-card">
                <span class="vit-evidence-badge">EVIDENCIA #1 • ESTADO INICIAL</span>
            </div>
            """, unsafe_allow_html=True)
            st.image(path_antes, caption="1. Estado Inicial del Formulario (Previo a Inyección)", use_container_width=True)
        else:
            st.info("No se ha registrado la captura previa.")
    
    with col_despues:
        if os.path.exists(path_despues):
            st.markdown("""
            <div class="vit-evidence-card">
                <span class="vit-evidence-badge">EVIDENCIA #2 • TRAS INYECCIÓN FAKER</span>
            </div>
            """, unsafe_allow_html=True)
            st.image(path_despues, caption="2. Estado Posterior tras Inyección Automatizada de Datos Sintéticos", use_container_width=True)
        else:
            st.info("No se ha registrado la captura posterior.")

# ------------------------------------------------------------------------------
# TAB 3: REPORTES CONSOLIDADOS Y EXPORTACIÓN
# ------------------------------------------------------------------------------
with tab_reports:
    st.markdown("""
    <div style="background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; padding: 14px 18px; margin-bottom: 16px;">
        <div style="font-weight: 700; color: #0B2545; font-size: 0.95rem;">
            Dictámenes Técnicos y Auditoría Consolidada
        </div>
        <div style="color: #64748B; font-size: 0.8rem; margin-top: 2px;">
            Generación del expediente técnico general y exportación de datos telemétricos en formato JSON para certificación.
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    col_run, col_download = st.columns([2, 1])
    
    with col_run:
        st.markdown("##### ⚙️ Escaneo General Dinámico")
        st.caption("Ejecuta de manera secuencial la validación de contratos, base de datos y auditoría WCAG.")
        
        if st.button("📊 Ejecutar Dictamen Completo para URL Objetivo", use_container_width=True):
            st.markdown("""
            <div class="vit-terminal-header">
                <div class="terminal-dots">
                    <span class="dot dot-red"></span>
                    <span class="dot dot-yellow"></span>
                    <span class="dot dot-green"></span>
                </div>
                <span>consola-qa@vit-lab:~$ python generate_qa_report.py</span>
            </div>
            """, unsafe_allow_html=True)
            with st.spinner(f"Generando auditoría completa sobre `{target_url}`..."):
                res = subprocess.run([sys.executable, "generate_qa_report.py", target_url], capture_output=True, text=True)
                
                if res.returncode == 0:
                    st.success("¡Dictamen consolidado generado con éxito!")
                    st.text_area("Telemetría de Ejecución (stdout)", res.stdout, height=220)
                    st.rerun()
                else:
                    st.error("❌ Error en la ejecución de la auditoría general:")
                    st.text_area("Registro de Fallos (stderr)", res.stderr, height=220)

    with col_download:
        st.markdown("##### 📥 Exportación Oficial")
        st.caption("Descarga el expediente estructurado con todas las métricas registradas.")
        
        json_bytes = json.dumps(report if report else {"info": "Sin datos registrados"}, indent=4, ensure_ascii=False).encode("utf-8")
        
        st.download_button(
            label="📥 Descargar Dictamen Técnico JSON",
            data=json_bytes,
            file_name=f"dictamen_qa_vit_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            mime="application/json",
            use_container_width=True
        )

# ==============================================================================
# 9. PIE DE PÁGINA INSTITUCIONAL CORPORATIVO (VIT)
# ==============================================================================
st.markdown("""
<div class="vit-footer">
    <div class="vit-footer-grid">
        <div>
            <div class="vit-footer-title">
                VENEZOLANA DE INDUSTRIA TECNOLÓGICA, C.A. (VIT)
            </div>
            <div>
                <strong>RIF:</strong> G-20006767-4 • Adscrita al Ministerio del Poder Popular para Industrias y Producción Nacional
            </div>
            <div>
                <strong>Sede Industrial:</strong> Av. Independencia, Zona Franca Industrial, Comercial y de Servicios de Paraguaná (ZONFIPCA), Punto Fijo, Estado Falcón, República Bolivariana de Venezuela.
            </div>
        </div>
        <div style="text-align: right;">
            <div style="font-weight: 700; color: #0B2545;">Ecosistema QA / QC</div>
            <div>Gerencia de Desarrollo & Control de Calidad</div>
            <div style="color: #C8102E; font-weight: 600; margin-top: 4px;">
                "Innovación y soberanía con talento venezolano"
            </div>
        </div>
    </div>
    <div class="vit-footer-copy">
        Documento y aplicativo para uso técnico interno y evaluación de pasantías académicas en aseguramiento de calidad de software.
    </div>
</div>
""", unsafe_allow_html=True)
