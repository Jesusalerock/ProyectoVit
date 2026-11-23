import pytest
from urllib.parse import urlparse, urljoin
from playwright.sync_api import Page

def test_crawl_internal_links_and_check_404(page: Page):
    """
    Actividad 3.1 & 2.3: Mapeo continuo de rutas y detección de enlaces rotos/404.
    """
    base_url = "http://127.0.0.1:8000"
    visited_urls = set()
    urls_to_visit = [base_url]
    broken_links = []
    working_links = []

    print(f"\n[CRAWLER] Iniciando mapeo de rutas desde: {base_url}")

    while urls_to_visit:
        current_url = urls_to_visit.pop(0)
        if current_url in visited_urls:
            continue

        visited_urls.add(current_url)
        response = page.goto(current_url)

        if response is None or response.status >= 400:
            status_code = response.status if response else "SIN_RESPUESTA"
            broken_links.append((current_url, status_code))
            continue

        working_links.append((current_url, response.status))

        # Extraer todos los enlaces de la página
        links = page.query_selector_all("a[href]")
        for link in links:
            href = link.get_attribute("href")
            if not href:
                continue

            full_url = urljoin(base_url, href)

            # Filtrar solo enlaces del mismo dominio
            if urlparse(full_url).netloc == urlparse(base_url).netloc:
                if full_url not in visited_urls and full_url not in urls_to_visit:
                    urls_to_visit.append(full_url)

    print(f"\n========================================================")
    print(f"  RESUMEN DE RASTREO Y DETECCIÓN DE ENLACES ROTOS")
    print(f"========================================================")
    print(f"Rutas mapeadas correctamente ({len(working_links)}):")
    for url, code in working_links:
        print(f"  [OK {code}] -> {url}")

    if broken_links:
        print(f"\nEnlaces rotos/errores detectados ({len(broken_links)}):")
        for url, code in broken_links:
            print(f"  [ERROR {code}] -> {url}")
    else:
        print("\n¡No se detectaron enlaces rotos o errores HTTP 404!")

    # La prueba falla si se encuentran enlaces rotos en el sistema
    assert len(broken_links) == 0, f"Se encontraron {len(broken_links)} enlaces rotos: {broken_links}"