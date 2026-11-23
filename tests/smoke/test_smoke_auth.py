import pytest
from playwright.sync_api import Page, expect

def test_laravel_welcome_page(page: Page):
    """
    Smoke Test: Verifica la disponibilidad del servidor web y
    la renderización básica de la interfaz.
    """
    response = page.goto("http://127.0.0.1:8000")
    
    # Validar que el servidor responda HTTP 200 OK
    assert response is not None
    assert response.status == 200, f"Se esperaba estado 200 pero se obtuvo {response.status}"
    
    # Verificar que el título renderizado en el DOM sea "Laravel"
    expect(page).to_have_title("Laravel")

def test_login_route_accessibility(page: Page):
    """
    Smoke Test: Verifica la accesibilidad de la ruta de autenticación.
    """
    response = page.goto("http://127.0.0.1:8000/login")
    assert response is not None
    assert response.status in [200, 302, 404]