import pytest
import requests

BASE_URL = "http://127.0.0.1:8000"

def test_api_returns_synthetic_user_data():
    """
    Actividad 4.1: Valida la estabilidad del backend y la persistencia
    de datos sintéticos en PostgreSQL a través de la API de Laravel.
    """
    response = requests.get(f"{BASE_URL}/api/user", headers={"Accept": "application/json"})

    # Verificar que el servidor y PostgreSQL respondan sin errores 500/404
    assert response.status_code == 200, f"Fallo HTTP {response.status_code}: {response.text}"

    data = response.json()

    # Validar integridad estructural del registro retornado por la DB
    assert "id" in data, "El objeto devuelto no contiene la clave 'id'"
    assert "name" in data, "El objeto devuelto no contiene la clave 'name'"
    assert "email" in data, "El objeto devuelto no contiene la clave 'email'"
    
    # Comprobar que los tipos de datos corresponden a los modelos de la app
    assert isinstance(data["id"], int)
    assert isinstance(data["name"], str)
    assert "@" in data["email"]

    print(f"\n[INTEGRACIÓN DB OK] Usuario activo en PostgreSQL: {data['name']} <{data['email']}>")