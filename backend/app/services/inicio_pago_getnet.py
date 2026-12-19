
from sqlalchemy.orm import Session

from app.models.venta import Venta
from app.models.intento_pago import IntentoPago

from app.services.procesamiento_pagos import (
    reservar_intento_pago,
    registrar_ticket_pago,
    registrar_inicio_envio,
)

from app.services.solicitud_pago_getnet import (
    preparar_solicitud_intento,
)


class InicioPagoGetnetError(Exception):
    pass


def iniciar_pago_getnet(
    db: Session,
    intento_id: int
):
    """
    Prepara y registra de forma persistente
    el inicio de un pago Getnet.

    IMPORTANTE:
    - NO realiza solicitudes HTTP.
    - NO envía una venta al POS.
    - NO confirma un pago.
    - NO permite reutilizar un intento iniciado.

    El commit se realiza antes de retornar
    la solicitud preparada.
    """

    if (
        not isinstance(intento_id, int)
        or isinstance(intento_id, bool)
        or intento_id <= 0
    ):
        raise InicioPagoGetnetError(
            "El identificador del intento no es válido"
        )

    try:
        # 1. Reservar el intento.
        intento = reservar_intento_pago(
            db,
            intento_id
        )

        # 2. Crear una referencia comercial
        # estable a partir de los identificadores.
        ticket = (
            f"SMARTPOS-{intento.venta_id}-{intento.id}"
        )

        # 3. Registrar el ticket.
        registrar_ticket_pago(
            db,
            intento_id,
            ticket
        )

        # 4. Preparar SALE utilizando
        # los datos de PostgreSQL.
        solicitud = preparar_solicitud_intento(
            db,
            intento_id
        )

        # 5. Registrar el inicio del envío.
        registrar_inicio_envio(
            db,
            intento_id
        )

        # 6. Confirmar la transacción
        # ANTES de cualquier HTTP.
        db.commit()

        return {
            "mensaje": (
                "Inicio de pago registrado "
                "en PostgreSQL"
            ),
            "venta_id": intento.venta_id,
            "intento_id": intento_id,
            "ticket": ticket,
            "custom_id": solicitud["customId"],
            "monto": solicitud["amount"],
            "solicitud": solicitud,
            "enviado_getnet": False,
            "pago_aprobado": False,
            "requiere_verificacion": True
        }

    except Exception:
        db.rollback()
        raise
