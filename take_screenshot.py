import os
import sys
from playwright.sync_api import sync_playwright

# Obtener URL desde argumentos de consola o usar el servidor local por defecto
target_url = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8000'

screenshots_dir = os.environ.get("QA_SCREENSHOTS_DIR") or 'tests/screenshots'
os.makedirs(screenshots_dir, exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(viewport={'width': 1280, 'height': 720})
    page = context.new_page()

    page.goto(target_url, wait_until='networkidle')
    page.wait_for_timeout(1000)

    path = os.path.join(screenshots_dir, 'vista_principal_nativa.png')
    page.screenshot(path=path, full_page=True)
    browser.close()

print(f"[OK] Captura nativa de {target_url} guardada en {path}")