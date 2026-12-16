# Suite Automatizada de Control de Calidad (QA) - VIT

Herramienta en Python (Streamlit + Playwright) para auditoría de accesibilidad **WCAG 2.1 AA**, validación multi-método de contratos API (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`), inyección de datos sintéticos con Faker y gestión multiusuario con espacios aislados.

## Requisitos e instalación

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/playwright install chromium
```

## Ejecución

```bash
.venv/bin/streamlit run dashboard.py
```

## Base de datos de usuarios

- Por defecto utiliza **SQLite local** (`data/qa_users.db`).
- Para usar **PostgreSQL**, configura las variables `DB_CONNECTION=pgsql`, `DB_HOST`, `DB_PORT`, `DB_DATABASE`, `DB_USERNAME` y `DB_PASSWORD` en `.env` (ver `.env.example`).
