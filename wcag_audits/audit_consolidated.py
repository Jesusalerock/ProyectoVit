import os
import re
import sys
from urllib.parse import urlparse, urljoin, urldefrag
from playwright.sync_api import sync_playwright
from wcag_contrast_ratio import rgb as contrast_ratio

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from api_contract_validator import detect_auth_mode, load_qa_config

MAX_PAGES = 15
SKIP_URL_KEYWORDS = ("logout", "signout", "cerrar-sesion", "delete", "destroy")


def parse_rgb(color_str: str) -> tuple[float, float, float]:
    numbers = [int(n) for n in re.findall(r"\d+", str(color_str or ""))]
    if len(numbers) >= 3:
        return (numbers[0] / 255.0, numbers[1] / 255.0, numbers[2] / 255.0)
    return (0.0, 0.0, 0.0)


def _normalize_url(raw_url: str) -> str:
    url = str(raw_url or "http://127.0.0.1:8000").strip()
    if not url.startswith(("http://", "https://")):
        url = f"http://{url}"
    return urldefrag(url)[0]


def _maybe_ui_login(page, config):
    if not config or detect_auth_mode(config.get("auth", {})) != "ui":
        return
    auth_cfg = config.get("auth", {})
    login_url = str(auth_cfg.get("login_url", "") or "").strip()
    if not login_url:
        return
    try:
        page.goto(login_url, wait_until="domcontentloaded", timeout=10000)
        page.fill(auth_cfg["username_selector"], auth_cfg["credentials"]["user"])
        page.fill(auth_cfg["password_selector"], auth_cfg["credentials"]["pass"])
        page.click(auth_cfg["submit_selector"])
        page.wait_for_load_state("networkidle", timeout=6000)
    except Exception as exc:
        print(f"[AUTH WARNING] No se pudo completar el login UI previo: {exc}")


def run_consolidated_audit(start_url: str, max_pages: int = MAX_PAGES) -> int:
    start_url = _normalize_url(start_url)
    start_netloc = urlparse(start_url).netloc
    config = load_qa_config(os.environ.get("QA_CONFIG_PATH"))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 720})
        page = context.new_page()

        _maybe_ui_login(page, config)

        visited_urls = set()
        urls_to_visit = [start_url]
        total_passed = 0
        total_failed = 0
        initial_failed = False

        print("\n========================================================")
        print("  AUDITORÍA CONSOLIDADA - RASTREO Y WCAG 2.1 (NIVEL AA)")
        print(f"  URL Inicial: {start_url} (máx. {max_pages} rutas)")
        print("========================================================\n")

        while urls_to_visit and len(visited_urls) < max_pages:
            current_url = urls_to_visit.pop(0)
            if current_url in visited_urls:
                continue

            visited_urls.add(current_url)
            print(f"--> Analizando ruta: {current_url}")

            try:
                response = page.goto(current_url, wait_until="domcontentloaded", timeout=10000)
                try:
                    page.wait_for_load_state("networkidle", timeout=3000)
                except Exception:
                    pass
            except Exception as exc:
                print(f"    [ERROR CONEXIÓN] No se pudo acceder a la ruta: {exc}\n")
                if current_url == start_url:
                    initial_failed = True
                continue

            if not response or response.status >= 400:
                code = response.status if response else "NO_RESP"
                print(f"    [ERROR {code}] No se pudo cargar la ruta.\n")
                if current_url == start_url:
                    initial_failed = True
                continue

            # Extraer enlaces internos válidos (evita mailto:, tel:, javascript:, anclas y logout)
            links = page.query_selector_all("a[href]")
            for link in links:
                href = (link.get_attribute("href") or "").strip()
                if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                    continue
                full_url = urldefrag(urljoin(current_url, href))[0]
                parsed_full = urlparse(full_url)
                if parsed_full.scheme not in ("http", "https") or parsed_full.netloc != start_netloc:
                    continue
                if any(k in parsed_full.path.lower() for k in SKIP_URL_KEYWORDS):
                    continue
                if full_url not in visited_urls and full_url not in urls_to_visit:
                    urls_to_visit.append(full_url)

            # Evaluar contraste con fondo efectivo real (subiendo por ancestros si es transparente)
            nodes = page.evaluate("""
            () => {
                function getEffectiveBg(el) {
                    let curr = el;
                    while (curr && curr !== document) {
                        const bg = window.getComputedStyle(curr).backgroundColor;
                        if (bg && bg !== 'rgba(0, 0, 0, 0)' && bg !== 'transparent') return bg;
                        curr = curr.parentElement;
                    }
                    return 'rgb(255, 255, 255)';
                }
                const out = [];
                for (const el of document.querySelectorAll('h1, h2, h3, h4, p, a, button, span, label')) {
                    const st = window.getComputedStyle(el);
                    if (st.display === 'none' || st.visibility === 'hidden' || el.offsetWidth === 0 || el.offsetHeight === 0) continue;
                    const hasDirectText = Array.from(el.childNodes).some(n => n.nodeType === 3 && n.textContent.trim().length > 0);
                    if (!hasDirectText) continue;
                    const fontSize = parseFloat(st.fontSize) || 14;
                    const isBold = st.fontWeight === 'bold' || parseInt(st.fontWeight) >= 700;
                    out.push({
                        color: st.color,
                        bg: getEffectiveBg(el),
                        isLarge: fontSize >= 24 || (fontSize >= 18.66 && isBold)
                    });
                }
                return out;
            }
            """)

            page_passed = 0
            page_failed = 0
            for n in nodes:
                text_rgb = parse_rgb(n["color"])
                bg_rgb = parse_rgb(n["bg"])
                ratio = contrast_ratio(text_rgb, bg_rgb)
                required = 3.0 if n["isLarge"] else 4.5
                if ratio >= required:
                    page_passed += 1
                else:
                    page_failed += 1

            total_passed += page_passed
            total_failed += page_failed
            print(f"    [PÁGINA COMPLETADA] {page_passed} elementos PASS | {page_failed} elementos FAIL\n")

        browser.close()

        total_elements = total_passed + total_failed
        compliance_percentage = (total_passed / total_elements * 100) if total_elements > 0 else (0.0 if initial_failed else 100.0)

        print("========================================================")
        print("  RESUMEN GENERAL DE CALIDAD Y ACCESIBILIDAD WCAG 2.1")
        print("========================================================")
        print(f"Rutas mapeadas: {len(visited_urls)}")
        print(f"Elementos auditados: {total_elements}")
        print(f"Cumplimiento WCAG 2.1 (AA): {compliance_percentage:.2f}% ({total_passed} PASS / {total_failed} FAIL)")
        print("========================================================\n")
        return 1 if initial_failed else 0


if __name__ == "__main__":
    start_url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
    sys.exit(run_consolidated_audit(start_url))
