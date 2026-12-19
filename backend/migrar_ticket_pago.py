
from sqlalchemy import text

from app.database import engine


def migrar_ticket_pago():
    """
    Agrega la columna ticket_number
    a la tabla intentos_pago.

    No elimina registros existentes.
    No realiza solicitudes a Getnet.
    """

    print("INICIANDO MIGRACIÓN")
    print("Tabla: intentos_pago")
    print("Nueva columna: ticket_number")

    with engine.begin() as conexion:

        conexion.execute(
            text(
                """
                ALTER TABLE intentos_pago
                ADD COLUMN IF NOT EXISTS
                ticket_number VARCHAR(24)
                """
            )
        )

        resultado = conexion.execute(
            text(
                """
                SELECT
                    column_name,
                    data_type,
                    character_maximum_length,
                    is_nullable
                FROM information_schema.columns
                WHERE table_schema = current_schema()
                  AND table_name = 'intentos_pago'
                  AND column_name = 'ticket_number'
                """
            )
        ).mappings().first()

        if resultado is None:
            raise RuntimeError(
                "No se encontró la columna ticket_number"
            )

        if (
            resultado["data_type"] != "character varying"
            or resultado["character_maximum_length"] != 24
            or resultado["is_nullable"] != "YES"
        ):
            raise RuntimeError(
                "La columna existe, pero su definición "
                "no coincide con el modelo"
            )

        print()
        print("COLUMNA VERIFICADA")
        print("Nombre:", resultado["column_name"])
        print("Tipo:", resultado["data_type"])
        print(
            "Longitud máxima:",
            resultado["character_maximum_length"]
        )
        print(
            "Permite NULL:",
            resultado["is_nullable"]
        )

    print()
    print("MIGRACIÓN COMPLETADA CORRECTAMENTE")
    print("Envío a Getnet: NO")


if __name__ == "__main__":
    migrar_ticket_pago()
