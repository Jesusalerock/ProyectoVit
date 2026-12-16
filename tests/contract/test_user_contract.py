import os
import sys
import pytest
import requests

# Asegurar que la raíz del proyecto esté en sys.path al ejecutar pytest desde cualquier directorio
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from api_contract_validator import (
    evaluate_api_contract,
    get_valid_contracts,
    load_qa_config,
    normalize_method,
    normalize_origin,
    resolve_api_auth_headers,
)


def _load_runtime_contracts():
    config_path = os.environ.get("QA_CONFIG_PATH") or os.path.join(PROJECT_ROOT, "qa.config.json")
    config = load_qa_config(config_path)
    contracts = get_valid_contracts(config)
    return config, contracts


def pytest_generate_tests(metafunc):
    if "contract_case" in metafunc.fixturenames:
        config, contracts = _load_runtime_contracts()
        if not contracts:
            metafunc.parametrize("contract_case", [None], ids=["sin-contratos-configurados"])
        else:
            ids = [
                f"{idx + 1}: {normalize_method(c.get('method', 'GET'))} {c.get('endpoint', '').strip()}"
                for idx, c in enumerate(contracts)
            ]
            metafunc.parametrize("contract_case", contracts, ids=ids)


@pytest.fixture(scope="module")
def qa_runtime():
    config, _ = _load_runtime_contracts()
    target_url = config.get("target_url", "http://127.0.0.1:8000/qa-sandbox")
    origin = normalize_origin(target_url)
    headers, auth_error = resolve_api_auth_headers(config, target_url)
    session = requests.Session()
    yield {
        "config": config,
        "origin": origin,
        "headers": headers,
        "auth_error": auth_error,
        "session": session,
    }
    session.close()


def test_configured_api_contract(contract_case, qa_runtime):
    """
    Valida dinámicamente cada contrato API configurado en qa.config.json:
    soporta GET, POST, PUT, PATCH, DELETE, payload JSON, código HTTP esperado,
    campos requeridos (incluyendo rutas anidadas) y autenticación por token/API.
    """
    if contract_case is None:
        pytest.skip("No hay contratos API configurados en qa.config.json.")

    if qa_runtime["auth_error"]:
        pytest.fail(f"Error de autenticación API previo a los contratos: {qa_runtime['auth_error']}")

    result = evaluate_api_contract(
        contract=contract_case,
        origin=qa_runtime["origin"],
        base_headers=qa_runtime["headers"],
        session=qa_runtime["session"],
    )

    if result["estado"] != "PASS":
        detalles = [
            f"Método: {result['metodo']}",
            f"Endpoint: {result['endpoint']}",
            f"HTTP recibido: {result['http_status']} (esperado: {result['http_esperado']})",
        ]
        if result["campos_faltantes"]:
            detalles.append(f"Campos faltantes: {', '.join(result['campos_faltantes'])}")
        detalles.append(f"Motivo: {result['razon']}")
        pytest.fail(" | ".join(detalles))
