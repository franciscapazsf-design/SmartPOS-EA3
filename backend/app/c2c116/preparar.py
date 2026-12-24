"""Crea exclusivamente la bitácora de comandos. No inicia conexiones con Getnet."""

from app.database import engine

from .modelo import Registro

if __name__ == "__main__":
    if engine.dialect.name != "postgresql":
        raise SystemExit("La instalación requiere la base PostgreSQL de SmartPOS.")
    Registro.__table__.create(bind=engine, checkfirst=True)
    print("Bitácora c2c_operaciones disponible.")
