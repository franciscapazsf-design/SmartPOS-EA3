
from sqlalchemy import create_engine, text

from app.database import engine


def migrar_intentos_pago():
    """
    Agrega campos de seguimiento a intentos_pago.

    No elimina tablas ni registros existentes.
    No realiza operaciones con Getnet.
    """

    with engine.begin() as conexion:

        conexion.execute(
            text("""
                ALTER TABLE intentos_pago
                ADD COLUMN IF NOT EXISTS
                fecha_inicio_envio TIMESTAMPTZ
            """)
        )

        conexion.execute(
            text("""
                ALTER TABLE intentos_pago
                ADD COLUMN IF NOT EXISTS
                detalle_estado VARCHAR(250)
            """)
        )

    print("¡Migración completada correctamente!")
    print("Campo agregado: fecha_inicio_envio")
    print("Campo agregado: detalle_estado")
    print("Registros existentes: conservados")
    print("Envío a Getnet: NO")


if __name__ == "__main__":
    migrar_intentos_pago()
