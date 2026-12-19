
class ReferenciaGetnetError(Exception):
    pass


def validar_referencia_venta(
    solicitud: dict,
    numero_venta: int,
    numero_intento: int,
    monto_esperado: int,
    ticket_esperado: str
):
    """
    Comprueba que una solicitud SALE
    corresponde a la venta y al intento
    que SmartPOS espera procesar.

    No realiza solicitudes HTTP.
    No modifica PostgreSQL.
    No confirma pagos.
    """

    if not isinstance(solicitud, dict):
        raise ReferenciaGetnetError(
            "La solicitud Getnet no es válida"
        )

    if solicitud.get("command") != 100:
        raise ReferenciaGetnetError(
            "La solicitud no corresponde a SALE"
        )

    if (
        not isinstance(numero_venta, int)
        or isinstance(numero_venta, bool)
        or numero_venta <= 0
        or not isinstance(numero_intento, int)
        or isinstance(numero_intento, bool)
        or numero_intento <= 0
    ):
        raise ReferenciaGetnetError(
            "Los identificadores de venta "
            "e intento no son válidos"
        )

    if (
        not isinstance(monto_esperado, int)
        or isinstance(monto_esperado, bool)
        or monto_esperado <= 0
    ):
        raise ReferenciaGetnetError(
            "El monto esperado no es válido"
        )

    if (
        not isinstance(ticket_esperado, str)
        or not ticket_esperado.strip()
        or len(ticket_esperado) > 24
    ):
        raise ReferenciaGetnetError(
            "El ticket esperado no es válido"
        )

    custom_id_esperado = (
        f"SP-V{numero_venta}-I{numero_intento}"
    )

    if solicitud.get("customId") != custom_id_esperado:
        raise ReferenciaGetnetError(
            "El customId no corresponde "
            "a la venta y al intento"
        )

    if solicitud.get("amount") != monto_esperado:
        raise ReferenciaGetnetError(
            "El monto no corresponde a la venta"
        )

    if solicitud.get("ticketNumber") != ticket_esperado:
        raise ReferenciaGetnetError(
            "El ticket no corresponde al esperado"
        )

    return {
        "referencia_valida": True,
        "custom_id": custom_id_esperado,
        "ticket": ticket_esperado,
        "monto": monto_esperado,
        "puede_marcar_venta_pagada": False
    }
