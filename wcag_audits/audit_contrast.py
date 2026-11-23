import re
from playwright.sync_api import sync_playwright
from wcag_contrast_ratio import rgb as contrast_ratio

def parse_rgb(color_str: str) -> tuple[float, float, float]:
    """
    Convierte cadenas 'rgb(r, g, b)' o 'rgba(r, g, b, a)' a una tupla
    de valores flotantes normalizados (0.0 a 1.0) exigidos por wcag-contrast-ratio.
    """
    numbers = [int(n) for n in re.findall(r'\d+', color_str)]
    if len(numbers) >= 3:
        return (numbers[0] / 255.0, numbers[1] / 255.0, numbers[2] / 255.0)
    return (0.0, 0.0, 0.0)  # Fallback a negro

def run_wcag_contrast_audit(url: str):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(url)

        # Seleccionar elementos visibles de texto e interacción
        elements = page.query_selector_all("h1, h2, h3, p, a, button, span")
        
        print(f"\n========================================================")
        print(f"  AUDITORÍA DE ACCESIBILIDAD WCAG 2.1 - CONTRASTE DE COLOR")
        print(f"  URL Evaluada: {url}")
        print(f"========================================================\n")

        passed_count = 0
        failed_count = 0

        for elem in elements:
            text = elem.inner_text().strip()
            if not text:
                continue

            # Extraer propiedades CSS calculadas directamente del navegador
            color_css = page.evaluate("(e) => window.getComputedStyle(e).color", elem)
            bg_css = page.evaluate("(e) => window.getComputedStyle(e).backgroundColor", elem)

            text_rgb = parse_rgb(color_css)
            bg_rgb = parse_rgb(bg_css)

            # Si el fondo es transparente (rgba con alpha 0), asumir fondo blanco estándar (1.0, 1.0, 1.0)
            if bg_css == "rgba(0, 0, 0, 0)":
                bg_rgb = (1.0, 1.0, 1.0)

            # Calcular ratio de contraste según algoritmo WCAG 2.1 usando la función rgb
            ratio = contrast_ratio(text_rgb, bg_rgb)
            is_compliant = ratio >= 4.5  # Estándar AA para texto normal

            status_label = "PASS (AA)" if is_compliant else "FAIL (AA)"
            
            if is_compliant:
                passed_count += 1
            else:
                failed_count += 1

            snippet = text[:30] + "..." if len(text) > 30 else text
            print(f"[{status_label}] Ratio: {ratio:.2f}:1 | Texto: \"{snippet}\"")

        print(f"\n--------------------------------------------------------")
        print(f"Resumen: {passed_count} elementos aprobados | {failed_count} elementos reprobados")
        print(f"--------------------------------------------------------\n")

        browser.close()

if __name__ == "__main__":
    run_wcag_contrast_audit("http://127.0.0.1:8000")