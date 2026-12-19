
from app.services.identidad_getnet import (
    validar_identidad_transaccion,
    IdentidadGetnetError,
)

from app.services.conciliacion_getnet import (
    validar_venta_aprobada,
    ConciliacionGetnetError,
)


class ValidacionPagoGetnetError(Exception):
    pass


def validar_resultado_pago_getnet(
    respuesta_getnet: dict,
    id_pos_txs_esperado: str,
    monto_esperado: int,
    ticket_esperado: str,
):
    """
    Combina las validaciones preliminares de
    identidad y resultado de una venta SALE.

    Comprueba:
    - Identificador de la transacción Getnet.
    - Tipo de operación SALE.
    - Código de respuesta del POS.
    - Monto esperado.
    - Ticket esperado.

    No realiza solicitudes HTTP.
    No modifica PostgreSQL.
    No confirma ni registra pagos.

    La estructura real de SALE debe verificarse
    antes de habilitar la aprobación automática.
    """

    if (
        not isinstance(ticket_esperado, str)
        or not ticket_esperado
        or ticket_esperado != ticket_esperado.strip()
        or len(ticket_esperado) > 24
    ):
        raise ValidacionPagoGetnetError(
            "El ticket esperado no es válido"
        )

    try:
        validar_identidad_transaccion(
            respuesta_getnet=respuesta_getnet,
            id_pos_txs_esperado=id_pos_txs_esperado,
        )

        validar_venta_aprobada(
            respuesta_getnet=respuesta_getnet,
            monto_esperado=monto_esperado,
            ticket_esperado=ticket_esperado,
        )

    except (
        IdentidadGetnetError,
        ConciliacionGetnetError,
    ) as error:
        raise ValidacionPagoGetnetError(
            str(error)
        ) from error

    return {
        "identidad_confirmada": True,
        "monto_confirmado": True,
        "ticket_confirmado": True,
        "validaciones_preliminares": True,
        "requiere_confirmacion_sale_real": True,
        "puede_marcar_venta_pagada": False,
    }
