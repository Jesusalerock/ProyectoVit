import os
import sys
import pytest
import requests

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from api_contract_validator import (
    build_endpoint_url,
    load_qa_config,
    normalize_origin,
    resolve_api_auth_headers,
)


def test_database_integration_from_config():
    """
    Valida la integración con la base de datos (PostgreSQL) usando el endpoint
    'db_check.endpoint', la URL base y la autenticación API configuradas en el
    qa.config.json del usuario activo.
    """
    config_path = os.environ.get("QA_CONFIG_PATH") or os.path.join(PROJECT_ROOT, "qa.config.json")
    config = load_qa_config(config_path)

    db_cfg = config.get("db_check", {}) if isinstance(config.get("db_check"), dict) else {}
    raw_ep = str(db_cfg.get("endpoint", "") or "").strip()
    if not raw_ep:
        pytest.skip("No se definió 'db_check.endpoint' en la configuración del usuario (SKIPPED).")

    target_url = config.get("target_url", "http://127.0.0.1:8000/qa-sandbox")
    origin = normalize_origin(target_url)
    full_url = build_endpoint_url(origin, raw_ep)

    headers, auth_error = resolve_api_auth_headers(config, target_url)
    if auth_error:
        pytest.fail(f"Error de autenticación API antes de verificar DB: {auth_error}")

    try:
        response = requests.get(full_url, headers=headers, timeout=15)
    except Exception as exc:
        pytest.fail(f"No se pudo conectar al endpoint de verificación DB '{full_url}': {exc}")

    assert response.status_code == 200, (
        f"Fallo en verificación DB ({full_url}): HTTP {response.status_code} -> {response.text[:300]}"
    )

    try:
        data = response.json()
    except Exception:
        pytest.fail(f"El endpoint DB '{full_url}' respondió HTTP 200 pero no devolvió JSON válido.")

    if isinstance(data, dict):
        status_val = str(data.get("status", "") or "").strip().upper()
        if status_val in ("FAIL", "ERROR"):
            pytest.fail(f"El endpoint DB reportó fallo interno: {data}")
        if data.get("connected") is False or data.get("ok") is False:
            pytest.fail(f"El endpoint DB reportó conexión caída: {data}")

    print(f"\n[INTEGRACIÓN DB OK] {full_url} respondió HTTP 200 -> {str(data)[:220]}")
