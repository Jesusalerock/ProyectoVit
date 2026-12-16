import os
import sys
from playwright.sync_api import sync_playwright

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from api_contract_validator import detect_auth_mode, load_qa_config

raw_url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
target_url = raw_url if raw_url.startswith(("http://", "https://")) else f"http://{raw_url}"

screenshots_dir = os.environ.get("QA_SCREENSHOTS_DIR") or os.path.join("tests", "screenshots")
os.makedirs(screenshots_dir, exist_ok=True)
config = load_qa_config(os.environ.get("QA_CONFIG_PATH"))

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 720})
        page = context.new_page()

        # Si el usuario configuró login por interfaz UI, iniciar sesión antes de capturar
        if config and detect_auth_mode(config.get("auth", {})) == "ui":
            auth_cfg = config.get("auth", {})
            login_url = str(auth_cfg.get("login_url", "") or "").strip()
            if login_url:
                try:
                    page.goto(login_url, wait_until="domcontentloaded", timeout=10000)
                    page.fill(auth_cfg["username_selector"], auth_cfg["credentials"]["user"])
                    page.fill(auth_cfg["password_selector"], auth_cfg["credentials"]["pass"])
                    page.click(auth_cfg["submit_selector"])
                    page.wait_for_load_state("networkidle", timeout=6000)
                except Exception:
                    pass

        page.goto(target_url, wait_until="domcontentloaded", timeout=12000)
        try:
            page.wait_for_load_state("networkidle", timeout=4000)
        except Exception:
            pass
        page.wait_for_timeout(600)

        path = os.path.join(screenshots_dir, "vista_principal_nativa.png")
        page.screenshot(path=path, full_page=True)
        browser.close()

    print(f"[OK] Captura nativa de {target_url} guardada en {path}")
except Exception as exc:
    sys.stderr.write(f"[ERROR] No se pudo capturar '{target_url}': {exc}\n")
    sys.exit(1)
