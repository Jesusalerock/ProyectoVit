import sys
import json
import os
import re
from urllib.parse import urlparse
from datetime import datetime
from playwright.sync_api import sync_playwright


def load_config():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(script_dir, 'qa.config.json'),
        os.path.join(os.getcwd(), 'qa.config.json'),
        'qa.config.json'
    ]
    
    for path in candidates:
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if data and isinstance(data, dict):
                        sys.stderr.write(f"\n[CONFIG SUCCESS]: Cargado exitosamente desde '{path}'\n")
                        return data
            except Exception as e:
                sys.stderr.write(f"\n[CONFIG ERROR]: Archivo hallado en '{path}', pero falló la lectura JSON: {str(e)}\n")
                return {}
                
    sys.stderr.write("\n[CONFIG WARNING]: No se encontró 'qa.config.json' en ninguna de estas rutas:\n")
    for c in candidates:
        sys.stderr.write(f"  - {c}\n")
    return {}


# Intentar importar Faker con fallback si no está instalado
FAKER_ERROR_MSG = None
try:
    from faker import Faker
    try:
        fake = Faker('es_VE')
    except Exception:
        try:
            fake = Faker('es_MX')
        except Exception:
            fake = Faker('es')
            
    FAKER_AVAILABLE = True
except Exception as e:
    FAKER_AVAILABLE = False
    FAKER_ERROR_MSG = f"{type(e).__name__}: {str(e)}"

# 1. NORMALIZACIÓN DE LA URL OBJETIVO
_init_cfg = load_config()
if len(sys.argv) > 1:
    raw_url = sys.argv[1]
else:
    raw_url = _init_cfg.get("target_url", "http://127.0.0.1:8000/qa-sandbox")

if not raw_url.startswith(('http://', 'https://')):
    target_url = f"http://{raw_url}"
else:
    target_url = raw_url

project_root = sys.argv[2] if len(sys.argv) > 2 else '.'


# ==========================================
# 1. CÁLCULOS CROMÁTICOS DE CONTRASTE
# ==========================================

def parse_rgb(color_str):
    nums = [int(n) for n in re.findall(r'\d+', color_str)]
    return nums[:3] if len(nums) >= 3 else [255, 255, 255]


def get_relative_luminance(rgb):
    rs, gs, bs = [x / 255.0 for x in rgb]
    r = rs / 12.92 if rs <= 0.04045 else ((rs + 0.055) / 1.055) ** 2.4
    g = gs / 12.92 if gs <= 0.04045 else ((gs + 0.055) / 1.055) ** 2.4
    b = bs / 12.92 if bs <= 0.04045 else ((bs + 0.055) / 1.055) ** 2.4
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def calculate_contrast_ratio(rgb1, rgb2):
    l1 = get_relative_luminance(rgb1)
    l2 = get_relative_luminance(rgb2)
    lighter, darker = max(l1, l2), min(l1, l2)
    return round((lighter + 0.05) / (darker + 0.05), 2)


# ==========================================
# 2. MÉTRICAS DE CÓDIGO Y MODULARIZACIÓN
# ==========================================

MAX_LINES_THRESHOLD = 300
ALLOWED_EXTENSIONS = ('.php', '.vue', '.js', '.py', '.ts')


def analyze_source_code_metrics(root_dir):
    code_issues = []
    total_lines = 0
    total_files = 0

    IGNORED_DIRS = {
        '.venv', 'venv', 'node_modules', 'vendor', '.git', 
        'storage', 'public/build', 'dist', 'reports', '__pycache__',
        'tests', 'wcag_audits', 'assets', '.gemini', '.pytest_cache', 'cache'
    }

    # Herramientas del entorno de pruebas y dashboard que no forman parte del código auditado
    IGNORED_FILES = {
        'generate_qa_report.py', 'dashboard.py', 'config_editor.py',
        'take_screenshot.py', 'test.py'
    }

    try:
        for root, dirs, files in os.walk(root_dir):
            dirs[:] = [d for d in dirs if d not in IGNORED_DIRS]

            for file in files:
                if file in IGNORED_FILES:
                    continue
                if file.endswith(ALLOWED_EXTENSIONS):
                    file_path = os.path.join(root, file)
                    total_files += 1
                    try:
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            lines = [line.strip() for line in f if line.strip() and not line.strip().startswith(('//', '#', '/*', '*'))]
                            line_count = len(lines)
                            total_lines += line_count

                            if line_count > MAX_LINES_THRESHOLD:
                                rel_path = os.path.relpath(file_path, root_dir)
                                code_issues.append({
                                    "criterio": "Mantenibilidad (Modularización)",
                                    "elemento": f"Archivo: {rel_path}",
                                    "selector": rel_path,
                                    "ratio_medido": f"{line_count} líneas",
                                    "ratio_requerido": f"<= {MAX_LINES_THRESHOLD} líneas",
                                    "estado": "WARNING",
                                    "severidad": "MEDIUM",
                                    "sugerencia": f"El archivo supera las {MAX_LINES_THRESHOLD} líneas de código ({line_count} líneas efectivas)."
                                })
                    except Exception:
                        pass
    except Exception:
        pass

    return {
        "total_archivos": total_files,
        "total_lineas_codigo": total_lines,
        "advertencias": code_issues
    }


# ==========================================
# 3. VERIFICACIÓN DE BACKEND VÍA PLAYWRIGHT REQUEST
# ==========================================

def _build_endpoint_url(origin, raw_endpoint):
    ep = str(raw_endpoint or "").strip()
    if ep.startswith(("http://", "https://")):
        return ep
    return f"{origin}/{ep.lstrip('/')}"


def _evaluate_api_contract(page, origin, headers_json, contract):
    raw_ep = str(contract.get("endpoint", "") or "").strip()
    full_ep = _build_endpoint_url(origin, raw_ep)
    raw_fields = contract.get("required_fields", ["id"])
    campos_requeridos = raw_fields if isinstance(raw_fields, list) else []

    try:
        res = page.request.get(full_ep, headers=headers_json)
        http_status = res.status
        if http_status != 200:
            return {
                "ruta": raw_ep,
                "endpoint": full_ep,
                "estado": "FAIL",
                "http_status": http_status,
                "campos_requeridos": campos_requeridos,
                "campos_faltantes": [],
                "razon": f"Error HTTP {http_status}: Estado no exitoso.",
            }

        data = res.json()
        target_obj = data[0] if isinstance(data, list) and len(data) > 0 else data
        if isinstance(data, list) and len(data) == 0:
            if campos_requeridos:
                return {
                    "ruta": raw_ep,
                    "endpoint": full_ep,
                    "estado": "FAIL",
                    "http_status": http_status,
                    "campos_requeridos": campos_requeridos,
                    "campos_faltantes": campos_requeridos,
                    "razon": f"Respuesta JSON vacía ([]). Faltan campos: {campos_requeridos}.",
                }
        elif not isinstance(target_obj, dict):
            if campos_requeridos:
                return {
                    "ruta": raw_ep,
                    "endpoint": full_ep,
                    "estado": "FAIL",
                    "http_status": http_status,
                    "campos_requeridos": campos_requeridos,
                    "campos_faltantes": campos_requeridos,
                    "razon": "La respuesta JSON no es un objeto válido para validar campos.",
                }

        missing = [c for c in campos_requeridos if c not in target_obj] if isinstance(target_obj, dict) else []
        if missing:
            return {
                "ruta": raw_ep,
                "endpoint": full_ep,
                "estado": "FAIL",
                "http_status": http_status,
                "campos_requeridos": campos_requeridos,
                "campos_faltantes": missing,
                "razon": f"Contrato de API violado. Faltan campos: {missing}.",
            }

        return {
            "ruta": raw_ep,
            "endpoint": full_ep,
            "estado": "PASS",
            "http_status": http_status,
            "campos_requeridos": campos_requeridos,
            "campos_faltantes": [],
            "razon": "El contrato de la API se cumple correctamente (Estructura JSON válida).",
        }
    except Exception as e:
        return {
            "ruta": raw_ep,
            "endpoint": full_ep,
            "estado": "FAIL",
            "http_status": None,
            "campos_requeridos": campos_requeridos,
            "campos_faltantes": [],
            "razon": f"Excepción al evaluar API: {str(e)}",
        }


def check_backend_integrations_playwright(page, base_url, config=None):
    parsed = urlparse(base_url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    headers_json = {"Accept": "application/json"}

    if config is None:
        config = load_config()

    raw_contracts = config.get("api_contracts", [])
    api_contracts = [
        c for c in raw_contracts
        if isinstance(c, dict) and str(c.get("endpoint", "") or "").strip()
    ] if isinstance(raw_contracts, list) else []
    db_config = config.get("db_check", {})

    if api_contracts or db_config.get("endpoint"):
        contratos_detalle = []
        if api_contracts:
            for contract in api_contracts:
                resultado = _evaluate_api_contract(page, origin, headers_json, contract)
                contratos_detalle.append(resultado)
                sys.stderr.write(
                    f"[API CONTRACT] {resultado['estado']} | {resultado['endpoint']} "
                    f"(HTTP {resultado['http_status']}) -> {resultado['razon']}\n"
                )

            passed_count = sum(1 for c in contratos_detalle if c["estado"] == "PASS")
            failed_items = [c for c in contratos_detalle if c["estado"] == "FAIL"]
            pact_status = "PASS" if not failed_items else "FAIL"
            pact_endpoint = ", ".join(c["endpoint"] for c in contratos_detalle)
            if len(contratos_detalle) == 1:
                pact_razon = contratos_detalle[0]["razon"]
            elif not failed_items:
                pact_razon = f"Todos los contratos API ({passed_count}/{len(contratos_detalle)}) se cumplen correctamente."
            else:
                pact_razon = (
                    f"{len(failed_items)}/{len(contratos_detalle)} contratos fallaron: "
                    + "; ".join(f"{c['ruta']}: {c['razon']}" for c in failed_items)
                )
        else:
            pact_status = "SKIPPED"
            pact_endpoint = "N/A"
            pact_razon = "No se definieron contratos de API en qa.config.json."
            passed_count = 0
            failed_items = []

        db_status, db_endpoint, db_razon = "FAIL", "N/A", ""
        if db_config.get("endpoint"):
            db_endpoint = _build_endpoint_url(origin, db_config['endpoint'])
            try:
                res_db = page.request.get(db_endpoint, headers=headers_json)
                if res_db.status != 200:
                    db_razon = f"Fallo en conexión DB (HTTP {res_db.status})."
                else:
                    db_status = "PASS"
                    db_razon = "Conexión a base de datos activa y consultas SQL ejecutadas sin errores."
            except Exception as e:
                db_razon = f"Excepción DB: {str(e)}"
        else:
            db_status = "SKIPPED"
            db_razon = "No se definió endpoint de BD en qa.config.json."

        return {
            "contrato_api_pact": {
                "estado": pact_status,
                "endpoint": pact_endpoint,
                "razon": pact_razon,
                "total_evaluados": len(contratos_detalle),
                "aprobados": passed_count,
                "fallidos": len(failed_items),
                "resultados": contratos_detalle,
            },
            "integracion_postgresql": {"estado": db_status, "endpoint": db_endpoint, "razon": db_razon}
        }
    else:
        return {
            "contrato_api_pact": {
                "estado": "SKIPPED",
                "endpoint": "N/A",
                "razon": "No se definieron contratos de API en qa.config.json.",
                "total_evaluados": 0,
                "aprobados": 0,
                "fallidos": 0,
                "resultados": [],
            },
            "integracion_postgresql": {
                "estado": "SKIPPED",
                "endpoint": "N/A",
                "razon": "No se definió endpoint de verificación DB en qa.config.json."
            }
        }


# ==========================================
# 4. INYECCIÓN DE DATOS SINTÉTICOS (FAKER)
# ==========================================

def run_faker_automation(page):
    if not FAKER_AVAILABLE:
        return {
            "estado": "SKIPPED",
            "modulo": "Faker Data Generator",
            "mensaje": f"Librería Faker no disponible ({FAKER_ERROR_MSG})."
        }

    try:
        try:
            local_fake = Faker('es_VE')
        except Exception:
            try:
                local_fake = Faker('es_ES')
            except Exception:
                local_fake = Faker()

        forms = page.query_selector_all("form")
        if not forms:
            return {
                "estado": "SKIPPED",
                "modulo": "Faker Data Generator",
                "mensaje": "No se encontraron formularios (<form>) en la vista auditada."
            }

        form = forms[0]
        inputs = form.query_selector_all("input:not([type='hidden']):not([type='submit']):not([type='button']), select, textarea")

        if not inputs:
            return {
                "estado": "SKIPPED",
                "modulo": "Faker Data Generator",
                "mensaje": "Se encontró un <form> pero no contiene campos editables."
            }

        payload_inyectado = {}

        for el in inputs:
            try:
                inp_type = (el.get_attribute("type") or "text").lower()
                inp_name = (el.get_attribute("name") or "").lower()
                inp_id = (el.get_attribute("id") or "").lower()
                identifier = inp_name or inp_id or inp_type

                if "email" in identifier or inp_type == "email":
                    val = local_fake.email()
                    el.fill(val)
                    payload_inyectado[identifier] = val

                elif any(k in identifier for k in ["phone", "tel", "telefono", "celular"]):
                    prefix = local_fake.random_element(["0414", "0424", "0412", "0416", "0426"])
                    val = f"{prefix}-{local_fake.numerify('###-####')}"
                    el.fill(val)
                    payload_inyectado[identifier] = val

                elif any(k in identifier for k in ["cedula", "dni", "rut", "identity", "identificacion"]):
                    val = f"V-{local_fake.random_int(min=10000000, max=32000000)}"
                    el.fill(val)
                    payload_inyectado[identifier] = val

                elif any(k in identifier for k in ["nombre", "name", "user", "usuario"]):
                    val = f"{local_fake.first_name()} {local_fake.last_name()}"
                    el.fill(val)
                    payload_inyectado[identifier] = val

                elif inp_type == "text" or el.tag_name.lower() == "textarea":
                    val = local_fake.text(max_nb_chars=60)
                    el.fill(val)
                    payload_inyectado[identifier] = val

                elif inp_type == "number":
                    val = str(local_fake.random_int(min=1, max=100))
                    el.fill(val)
                    payload_inyectado[identifier] = val
            except Exception:
                continue

        submit_btn = form.query_selector("button[type='submit'], input[type='submit']")
        if submit_btn:
            try:
                submit_btn.click()
                page.wait_for_timeout(1000)
            except Exception:
                pass

        return {
            "estado": "PASS",
            "modulo": "Faker Data Generator",
            "campos_evaluados": len(payload_inyectado),
            "payload_inyectado": payload_inyectado
        }
    except Exception as e:
        return {
            "estado": "SKIPPED",
            "modulo": "Faker Data Generator",
            "mensaje": f"Omitido por excepción: {str(e)}"
        }


# ==========================================
# 5. EXTRACCIÓN AVANZADA DEL DOM Y EVIDENCIAS
# ==========================================

def audit_target_site(url, config=None):
    if not config:
        config = load_config()

    empty_dom = {"textNodes": [], "images": [], "inputs": [], "headings": []}

    # Preparar rutas de evidencias visuales y limpiar capturas anteriores
    script_dir = os.path.dirname(os.path.abspath(__file__))
    screenshots_dir = os.path.join(script_dir, 'tests', 'screenshots')
    os.makedirs(screenshots_dir, exist_ok=True)
    path_antes = os.path.join(screenshots_dir, '1_antes_faker.png')
    path_despues = os.path.join(screenshots_dir, '2_despues_faker.png')

    for old_img in (path_antes, path_despues):
        if os.path.exists(old_img):
            try:
                os.remove(old_img)
            except Exception:
                pass
    
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={'width': 1280, 'height': 720})
            page = context.new_page()

            # 1. Intentar navegar a la URL objetivo capturando fallos de conexión
            navigation_error = None
            try:
                page.goto(url, wait_until='domcontentloaded', timeout=8000)
            except Exception as err:
                navigation_error = str(err)

            # 2. Si la URL no existe o el servidor rehusó la conexión
            if navigation_error:
                browser.close()
                error_backend = {
                    "contrato_api_pact": {
                        "estado": "FAIL", 
                        "endpoint": url, 
                        "razon": f"Servidor inaccesible o URL inválida. Detalle: {navigation_error}"
                    },
                    "integracion_postgresql": {
                        "estado": "FAIL", 
                        "endpoint": url, 
                        "razon": "No se pudo establecer conexión con el host objetivo."
                    }
                }
                error_faker = {
                    "estado": "FAIL", 
                    "modulo": "Faker Data Generator", 
                    "mensaje": f"No se pudo cargar la vista. La URL '{url}' no responde."
                }
                return empty_dom, error_faker, error_backend, navigation_error

            # Flujo opcional de Login
            if config and config.get("auth", {}).get("enabled", False):
                auth_cfg = config["auth"]
                try:
                    page.goto(auth_cfg["login_url"], wait_until='domcontentloaded', timeout=8000)
                    page.fill(auth_cfg["username_selector"], auth_cfg["credentials"]["user"])
                    page.fill(auth_cfg["password_selector"], auth_cfg["credentials"]["pass"])
                    page.click(auth_cfg["submit_selector"])
                    page.wait_for_load_state("networkidle", timeout=8000)
                    page.goto(url, wait_until='domcontentloaded', timeout=8000)
                except Exception:
                    pass

            # Esperar estabilización inicial de estilos/fuentes
            try:
                page.wait_for_load_state("networkidle", timeout=4000)
            except Exception:
                pass

            # Verificación de Backend si la conexión fue exitosa
            backend_results = check_backend_integrations_playwright(page, url, config)

            eval_script = """
            () => {
                function getEffectiveBg(el) {
                    let curr = el;
                    while (curr && curr !== document) {
                        const st = window.getComputedStyle(curr);
                        if (st.backgroundColor && st.backgroundColor !== 'rgba(0, 0, 0, 0)' && st.backgroundColor !== 'transparent') {
                            return st.backgroundColor;
                        }
                        curr = curr.parentElement;
                    }
                    return 'rgb(255, 255, 255)';
                }

                const rootEl = document.body || document.documentElement;
                if (!rootEl) return { textNodes: [], images: [], inputs: [], headings: [] };

                const allElements = Array.from(rootEl.querySelectorAll('*'));
                const textNodes = [];

                for (const el of allElements) {
                    const style = window.getComputedStyle(el);
                    if (style.display === 'none' || style.visibility === 'hidden' || el.offsetWidth === 0 || el.offsetHeight === 0) continue;

                    const hasDirectText = Array.from(el.childNodes).some(node => node.nodeType === 3 && node.textContent.trim().length > 0);
                    if (!hasDirectText) continue;

                    const text = el.innerText ? el.innerText.trim() : '';
                    if (text.length < 2) continue;

                    const fontSize = parseFloat(style.fontSize);
                    const isBold = style.fontWeight === 'bold' || parseInt(style.fontWeight) >= 700;

                    textNodes.push({
                        tag: el.tagName.toLowerCase(),
                        texto: text.substring(0, 60),
                        color: style.color,
                        effectiveBg: getEffectiveBg(el),
                        isLargeText: fontSize >= 24 || (fontSize >= 18.66 && isBold),
                        href: el.getAttribute('href') || null
                    });
                }

                const images = Array.from(document.querySelectorAll('img')).map(img => ({
                    tag: 'img',
                    src: img.getAttribute('src') || '',
                    alt: img.getAttribute('alt')
                }));

                const inputs = Array.from(document.querySelectorAll('input, select, textarea')).map(input => {
                    const type = input.getAttribute('type') || 'text';
                    if (['hidden', 'submit', 'button', 'image'].includes(type)) return null;

                    const id = input.getAttribute('id');
                    let hasLabel = false;
                    if (id && document.querySelector(`label[for="${id}"]`)) hasLabel = true;
                    if (input.closest('label')) hasLabel = true;
                    if (input.getAttribute('aria-label') || input.getAttribute('title')) hasLabel = true;

                    return {
                        tag: input.tagName.toLowerCase(),
                        type: type,
                        id: id || 'sin-id',
                        name: input.getAttribute('name') || 'sin-nombre',
                        hasLabel: hasLabel
                    };
                }).filter(Boolean);

                const headings = Array.from(document.querySelectorAll('h1, h2, h3, h4, h5, h6')).map(h => ({
                    tag: h.tagName.toLowerCase(),
                    level: parseInt(h.tagName.substring(1)),
                    texto: (h.innerText || h.textContent || '').trim().substring(0, 50)
                }));

                return { textNodes, images, inputs, headings };
            }
            """
            dom_data = page.evaluate(eval_script)

            # 📸 1. Captura ANTES de inyectar datos o enviar formularios
            page.screenshot(path=path_antes, full_page=True)

            # 🤖 2. Inyección heurística de datos sintéticos con Faker
            faker_data = run_faker_automation(page)
            page.wait_for_timeout(500)

            # 📸 3. Captura DESPUÉS de la interacción con el formulario
            page.screenshot(path=path_despues, full_page=True)

            browser.close()

            return dom_data, faker_data, backend_results, None
        except Exception as fatal_err:
            error_backend = {
                "contrato_api_pact": {"estado": "FAIL", "endpoint": url, "razon": str(fatal_err)},
                "integracion_postgresql": {"estado": "FAIL", "endpoint": url, "razon": str(fatal_err)}
            }
            error_faker = {"estado": "FAIL", "modulo": "Faker Data Generator", "mensaje": str(fatal_err)}
            return empty_dom, error_faker, error_backend, str(fatal_err)


# ==========================================
# 6. EVALUADOR MULTICRITERIO DE REGLAS
# ==========================================

def run_wcag_21_rules(dom_data):
    all_results = []
    
    for el in dom_data.get('textNodes', []):
        text_clean = " ".join(el['texto'].split())
        color_rgb = parse_rgb(el['color'])
        bg_rgb = parse_rgb(el['effectiveBg'])
        ratio = calculate_contrast_ratio(color_rgb, bg_rgb)
        required_ratio = 3.0 if el['isLargeText'] else 4.5
        is_pass = ratio >= required_ratio

        if not is_pass:
            all_results.append({
                "criterio": "WCAG 1.4.3 (Contraste)",
                "elemento": f"{el['tag'].upper()}: {text_clean}",
                "selector": f"{el['tag']}" + (f"[href*='{el['href']}']" if el['href'] else ""),
                "ratio_medido": f"{ratio}:1",
                "ratio_requerido": f"{required_ratio}:1",
                "estado": "FAIL",
                "severidad": "CRITICAL" if ratio < 3.0 else "HIGH",
                "sugerencia": f"Aumentar relación de contraste entre el texto y el fondo a un mínimo de {required_ratio}:1."
            })

    for img in dom_data.get('images', []):
        alt = img['alt']
        if alt is None:
            all_results.append({
                "criterio": "WCAG 1.1.1 (Contenido No Textual)",
                "elemento": f"IMG: {img['src'].split('/')[-1] or 'imagen_sin_nombre'}",
                "selector": f"img[src*='{img['src'][:30]}']",
                "ratio_medido": "N/A",
                "ratio_requerido": "Atributo alt presente",
                "estado": "FAIL",
                "severidad": "CRITICAL",
                "sugerencia": "Agregar atributo 'alt' a la etiqueta <img> para lectores de pantalla."
            })

    for inp in dom_data.get('inputs', []):
        if not inp['hasLabel']:
            all_results.append({
                "criterio": "WCAG 1.3.1 / 4.1.2 (Etiquetas de Formulario)",
                "elemento": f"{inp['tag'].upper()} [type='{inp['type']}']",
                "selector": f"{inp['tag']}#{inp['id']}" if inp['id'] != 'sin-id' else f"{inp['tag']}[name='{inp['name']}']",
                "ratio_medido": "N/A",
                "ratio_requerido": "<label> o aria-label vinculado",
                "estado": "FAIL",
                "severidad": "HIGH",
                "sugerencia": "Asociar un elemento <label for='...'> o incluir atributo 'aria-label' en el campo."
            })

    headings = dom_data.get('headings', [])
    if headings:
        has_h1 = any(h['level'] == 1 for h in headings)
        if not has_h1:
            all_results.append({
                "criterio": "WCAG 1.3.1 (Estructura de Encabezados)",
                "elemento": "Estructura Global de la Página",
                "selector": "body",
                "ratio_medido": "N/A",
                "ratio_requerido": "Presencia de un encabezado <h1> principal",
                "estado": "FAIL",
                "severidad": "MEDIUM",
                "sugerencia": "Agregar un encabezado <h1> único que defina el propósito principal de la página."
            })

    total_auditados = len(dom_data.get('textNodes', [])) + len(dom_data.get('images', [])) + len(dom_data.get('inputs', []))
    return all_results, total_auditados


# ==========================================
# 7. EJECUCIÓN PRINCIPAL CON MANEJO GLOBAL DE EXCEPCIONES
# ==========================================

if __name__ == '__main__':
    script_dir = os.path.dirname(os.path.abspath(__file__))
    config_file = os.path.join(script_dir, 'qa.config.json')
    config = {}

    if os.path.exists(config_file):
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
        except Exception:
            config = {}

    if len(sys.argv) > 1:
        raw_url = sys.argv[1]
    else:
        raw_url = config.get("target_url", "http://127.0.0.1:8000/qa-sandbox")

    if not raw_url.startswith(('http://', 'https://')):
        target_url = f"http://{raw_url}"
    else:
        target_url = raw_url

    try:
        is_local = "127.0.0.1" in target_url or "localhost" in target_url
        
        dom_data, faker_summary, backend_results, nav_error = audit_target_site(target_url, config)
        fail_items, total_auditados = run_wcag_21_rules(dom_data)
        
        if nav_error:
            fail_items.insert(0, {
                "criterio": "Disponibilidad de Red / URL Inaccesible",
                "elemento": f"URL Objetivo: {target_url}",
                "selector": "N/A",
                "ratio_medido": "Sin respuesta HTTP",
                "ratio_requerido": "Estado HTTP 200 OK",
                "estado": "FAIL",
                "severidad": "CRITICAL",
                "sugerencia": f"Verifica que el servidor esté encendido, el puerto abierto y la URL bien escrita. Detalle: {nav_error}"
            })

        metrics_summary = {"total_archivos": "N/A", "total_lineas_codigo": "N/A", "advertencias": []}

        if is_local:
            metrics_summary = analyze_source_code_metrics(project_root)
            fail_items.extend(metrics_summary["advertencias"])

        pass_count = total_auditados - len([i for i in fail_items if i.get("estado") == "FAIL"])

        rel_antes = os.path.join('tests', 'screenshots', '1_antes_faker.png')
        rel_despues = os.path.join('tests', 'screenshots', '2_despues_faker.png')
        
        report = {
            "fecha_ejecucion": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "url_objetivo": target_url,
            "conjuntos_reglas_aplicados": [
                "WCAG 2.1 (Nivel AA) - Ampliado (1.1.1, 1.3.1, 1.4.3, 4.1.2)",
                "Análisis de Mantenibilidad de Código (Modularización)",
                "Automatización de Formularios (Faker)",
                "VIT Design System (Standby)"
            ],
            "modulo_auditoria": "SISTEMA AUTOMATIZADO DE CONTROL DE CALIDAD - VIT",
            "resumen_ejecucion": {
                "contrato_api_pact": backend_results["contrato_api_pact"]["estado"],
                "integracion_postgresql": backend_results["integracion_postgresql"]["estado"],
                "archivos_fuente_analizados": metrics_summary["total_archivos"],
                "lineas_codigo_totales": metrics_summary["total_lineas_codigo"],
                "elementos_dom_auditados": total_auditados,
                "elementos_pass": max(0, pass_count),
                "elementos_fail_o_warning": len(fail_items)
            },
            "integracion_backend": backend_results,
            "automatizacion_faker": faker_summary,
            "fallos_accesibilidad": fail_items,
            "evidencias": {
                "captura_antes": rel_antes if os.path.exists(os.path.join(script_dir, rel_antes)) else None,
                "captura_despues": rel_despues if os.path.exists(os.path.join(script_dir, rel_despues)) else None
            }
        }

        os.makedirs('reports', exist_ok=True)
        with open('reports/reporte_qa.json', 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=4, ensure_ascii=False)

        sys.stdout.write(json.dumps(report, indent=4, ensure_ascii=False))
        sys.stdout.flush()

    except Exception as fatal_error:
        fallback_report = {
            "fecha_ejecucion": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "url_objetivo": target_url,
            "modulo_auditoria": "SISTEMA AUTOMATIZADO DE CONTROL DE CALIDAD - VIT",
            "resumen_ejecucion": {
                "contrato_api_pact": "FAIL",
                "integracion_postgresql": "FAIL",
                "archivos_fuente_analizados": 0,
                "lineas_codigo_totales": 0,
                "elementos_dom_auditados": 0,
                "elementos_pass": 0,
                "elementos_fail_o_warning": 1
            },
            "integracion_backend": {
                "contrato_api_pact": {"estado": "FAIL", "endpoint": target_url, "razon": str(fatal_error)},
                "integracion_postgresql": {"estado": "FAIL", "endpoint": target_url, "razon": str(fatal_error)}
            },
            "fallos_accesibilidad": [{
                "criterio": "Ejecución del Script",
                "elemento": "Motor QA Python",
                "selector": "script",
                "estado": "FAIL",
                "severidad": "CRITICAL",
                "sugerencia": f"Error interno en la ejecución: {str(fatal_error)}"
            }],
            "evidencias": {
                "captura_antes": None,
                "captura_despues": None
            }
        }
        os.makedirs('reports', exist_ok=True)
        with open('reports/reporte_qa.json', 'w', encoding='utf-8') as f:
            json.dump(fallback_report, f, indent=4, ensure_ascii=False)

        sys.stdout.write(json.dumps(fallback_report, indent=4, ensure_ascii=False))
        sys.stdout.flush()