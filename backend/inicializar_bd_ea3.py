"""Crea solo tablas faltantes en una BD local NUEVA de demostración, sin datos ni migraciones."""
from pathlib import Path
from sqlalchemy.engine import make_url
from dotenv import dotenv_values
import os

from sqlalchemy import inspect

ruta_env = Path(__file__).resolve().with_name(".env")
valor = os.environ.get("DATABASE_URL") or dotenv_values(ruta_env).get("DATABASE_URL")
if not valor:
    raise SystemExit("Configura DATABASE_URL local en backend/.env.")
url = make_url(valor)
if (
    url.get_backend_name() != "postgresql"
    or url.host not in ("127.0.0.1", "localhost", "::1")
    or url.database not in ("smartpos_demo_ea3", "smartpos_test_db")
):
    raise SystemExit("Solo PostgreSQL local: smartpos_demo_ea3 o smartpos_test_db.")
if (os.getenv("SMARTPOS_C2C_MODO") or dotenv_values(ruta_env).get("SMARTPOS_C2C_MODO") or "SIMULADO") != "SIMULADO":
    raise SystemExit("Selecciona SMARTPOS_C2C_MODO=SIMULADO para inicializar.")
os.environ["DATABASE_URL"] = valor
os.environ["SMARTPOS_C2C_MODO"] = "SIMULADO"

# Importar main registra los modelos utilizados por los routers.
from main import app  # noqa: F401,E402
from app.database import Base, engine  # noqa: E402
try:
    Base.metadata.create_all(engine)
    tablas = inspect(engine).get_table_names()
    print("Tablas verificadas:", ", ".join(sorted(tablas)))
finally:
    engine.dispose()
