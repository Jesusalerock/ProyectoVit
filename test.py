import asyncio
from faker import Faker
from playwright.async_api import async_playwright

# Instancia de Faker
fake = Faker("es_ES")

async def main():
    # 1. Generación de datos sintéticos con Faker
    print("--- Datos de prueba generados por Faker ---")
    print(f"Nombre: {fake.name()}")
    print(f"Correo: {fake.email()}")
    print(f"Empresa: {fake.company()}")
    print("-----------------------------------------\n")

    # 2. Prueba automatizada de navegador con Playwright
    async with async_playwright() as p:
        print("Iniciando navegador headless...")
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        print("Navegando a la página de prueba...")
        response = await page.goto("https://example.com")

        print(f"Código de respuesta HTTP: {response.status}")
        print(f"Título de la página: {await page.title()}")

        # Captura de pantalla de la prueba
        screenshot_path = "captura_inicio.png"
        await page.screenshot(path=screenshot_path)
        print(f"Captura guardada con éxito en: {screenshot_path}")

        await browser.close()
        print("\n¡Prueba de entorno completada con éxito en CachyOS!")

if __name__ == "__main__":
    asyncio.run(main())