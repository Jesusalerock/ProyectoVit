import pytest
from pact import Pact  # type: ignore

# Instancia principal de Pact
pact = Pact("FrontendApp", "LaravelApi")

def test_get_user_profile_contract():
    """
    Actividad 2.2: Define las expectativas de estructura JSON y
    código de respuesta para el endpoint de usuarios.
    """
    expected_response = {
        'id': 1,
        'name': 'Usuario Pruebas',
        'email': 'test@example.com'
    }

    (pact
     .upon_receiving('Una petición GET para obtener el perfil del usuario')
     .with_request('GET', '/api/user')
     .will_respond_with(200)
     .with_body(expected_response))

    # Iniciar el servidor mock de Pact
    with pact.serve() as srv:
        import requests
        response = requests.get(f"{srv.url}/api/user")
        
        assert response.status_code == 200
        assert response.json()['name'] == 'Usuario Pruebas'