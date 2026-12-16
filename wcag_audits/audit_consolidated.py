import re
import sys
import json
from urllib.parse import urlparse, urljoin
from playwright.sync_api import sync_playwright
from wcag_contrast_ratio import rgb as contrast_ratio

def parse_rgb(color_str: str) -> tuple[float, float, float]:
    numbers = [int(n) for n in re.findall(r'\d+', color_str)]
    if len(numbers) >= 3:
        return (numbers[0] / 255.0, numbers[1] / 255.0, numbers[2] / 255.0)
    return (0.0, 0.0, 0.0)

def run_consolidated_audit(start_url: str):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        visited_urls = set()
        urls_to_visit = [start_url]
        total_passed = 0
        total_failed = 0

        print(f"\n========================================================")
        print(f"  ACTIVIDAD 4.2: AUDITORÍA CONSOLIDADA - RASTREO Y WCAG 2.1")
        print(f"  URL Inicial: {start_url}")
        print(f"========================================================\n")

        while urls_to_visit:
            current_url = urls_to_visit.pop(0)
            if current_url in visited_urls:
                continue

            visited_urls.add(current_url)
            print(f"--> Analizando ruta: {current_url}")
            
            response = page.goto(current_url)
            if not response or response.status >= 400:
                print(f"    [ERROR {response.status if response else 'NO_RESP'}] No se pudo cargar la ruta.")
                continue

            # Extraer enlaces internos para seguir descubriendo rutas
            links = page.query_selector_all("a[href]")
            for link in links:
                href = link.get_attribute("href")
                if href:
                    full_url = urljoin(start_url, href)
                    if urlparse(full_url).netloc == urlparse(start_url).netloc:
                        if full_url not in visited_urls and full_url not in urls_to_visit:
                            urls_to_visit.append(full_url)

            # Auditar elementos interactivos y de texto
            elements = page.query_selector_all("h1, h2, h3, p, a, button, span")
            page_passed = 0
            page_failed = 0

            for elem in elements:
                text = elem.inner_text().strip()
                if not text:
                    continue

                color_css = page.evaluate("(e) => window.getComputedStyle(e).color", elem)
                bg_css = page.evaluate("(e) => window.getComputedStyle(e).backgroundColor", elem)

                text_rgb = parse_rgb(color_css)
                bg_rgb = parse_rgb(bg_css)
                if bg_css == "rgba(0, 0, 0, 0)":
                    bg_rgb = (1.0, 1.0, 1.0)

                ratio = contrast_ratio(text_rgb, bg_rgb)
                is_compliant = ratio >= 4.5

                if is_compliant:
                    page_passed += 1
                else:
                    page_failed += 1

            total_passed += page_passed
            total_failed += page_failed

            print(f"    [PÁGINA COMPLETADA] {page_passed} elementos PASS | {page_failed} elementos FAIL\n")

        browser.close()

        total_elements = total_passed + total_failed
        compliance_percentage = (total_passed / total_elements * 100) if total_elements > 0 else 100.0

        print(f"========================================================")
        print(f"  RESUMEN GENERAL DE CALIDAD Y ACCESIBILIDAD (ACTIVIDAD 4.2)")
        print(f"========================================================")
        print(f"Rutas mapeadas: {len(visited_urls)}")
        print(f"Elementos auditados: {total_elements}")
        print(f"Cumplimiento WCAG 2.1 (AA): {compliance_percentage:.2f}% ({total_passed} PASS / {total_failed} FAIL)")
        print(f"========================================================\n")

if __name__ == "__main__":
    start_url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
    run_consolidated_audit(start_url)