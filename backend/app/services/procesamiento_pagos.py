
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.venta import Venta
from app.models.intento_pago import IntentoPago


class ProcesamientoPagoError(Exception):
    pass


# --------------------------------------------------
# 1. RESERVAR INTENTO DE PAGO
# --------------------------------------------------

def reservar_intento_pago(
    db: Session,
    intento_id: int
):
    """
    Reserva un intento para procesamiento.

    No requiere ticket todavía.
    No envía solicitudes a Getnet.
    El llamador debe ejecutar db.commit().
    """

    referencia = db.get(IntentoPago, intento_id)

    if referencia is None:
        raise ProcesamientoPagoError(
            "Intento de pago no encontrado"
        )

    venta = db.scalar(
        select(Venta)
        .where(Venta.id == referencia.venta_id)
        .with_for_update()
    )

    if venta is None:
        raise ProcesamientoPagoError(
            "Venta asociada no encontrada"
        )

    intento = db.scalar(
        select(IntentoPago)
        .where(IntentoPago.id == intento_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if intento is None:
        raise ProcesamientoPagoError(
            "Intento de pago no encontrado"
        )

    if intento.estado != "CREADO":
        raise ProcesamientoPagoError(
            f"El intento está en estado {intento.estado}"
        )

    if venta.estado != "PENDIENTE":
        raise ProcesamientoPagoError(
            "La venta no está pendiente"
        )

    if intento.monto != venta.total:
        raise ProcesamientoPagoError(
            "El monto no coincide con la venta"
        )

    if intento.fecha_inicio_envio is not None:
        raise ProcesamientoPagoError(
            "El intento ya tiene una marca de envío"
        )

    if intento.id_transaccion_getnet is not None:
        raise ProcesamientoPagoError(
            "El intento ya tiene una transacción Getnet"
        )

    # Aquí NO exigimos ticket.
    # El ticket se registra después de reservar.

    intento.estado = "EN_PROCESO"

    db.flush()

    return intento


# --------------------------------------------------
# 2. MARCAR VERIFICACIÓN PENDIENTE
# --------------------------------------------------

def marcar_verificacion_pendiente(
    db: Session,
    intento_id: int
):
    """
    Marca un intento con resultado incierto.

    No realiza llamadas a Getnet.
    No confirma ni rechaza pagos.
    El llamador debe ejecutar db.commit().
    """

    referencia = db.get(IntentoPago, intento_id)

    if referencia is None:
        raise ProcesamientoPagoError(
            "Intento de pago no encontrado"
        )

    venta = db.scalar(
        select(Venta)
        .where(Venta.id == referencia.venta_id)
        .with_for_update()
    )

    if venta is None:
        raise ProcesamientoPagoError(
            "Venta asociada no encontrada"
        )

    intento = db.scalar(
        select(IntentoPago)
        .where(IntentoPago.id == intento_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if intento is None:
        raise ProcesamientoPagoError(
            "Intento de pago no encontrado"
        )

    if intento.estado != "EN_PROCESO":
        raise ProcesamientoPagoError(
            "El intento no está EN_PROCESO"
        )

    if venta.estado != "PENDIENTE":
        raise ProcesamientoPagoError(
            "La venta no está pendiente"
        )

    intento.estado = "VERIFICACION_PENDIENTE"

    db.flush()

    return intento


# --------------------------------------------------
# 3. REGISTRAR INICIO DE ENVÍO
# --------------------------------------------------

def registrar_inicio_envio(
    db: Session,
    intento_id: int
):
    """
    Registra el inicio del proceso de envío.

    Requiere un ticket válido previamente registrado.

    No realiza solicitudes HTTP.
    El llamador debe ejecutar db.commit()
    antes de enviar una venta a Getnet.
    """

    referencia = db.get(IntentoPago, intento_id)

    if referencia is None:
        raise ProcesamientoPagoError(
            "Intento de pago no encontrado"
        )

    venta = db.scalar(
        select(Venta)
        .where(Venta.id == referencia.venta_id)
        .with_for_update()
    )

    if venta is None:
        raise ProcesamientoPagoError(
            "Venta asociada no encontrada"
        )

    intento = db.scalar(
        select(IntentoPago)
        .where(IntentoPago.id == intento_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if intento is None:
        raise ProcesamientoPagoError(
            "Intento de pago no encontrado"
        )

    if venta.estado != "PENDIENTE":
        raise ProcesamientoPagoError(
            "La venta no está pendiente"
        )

    if intento.estado != "EN_PROCESO":
        raise ProcesamientoPagoError(
            "El intento debe estar EN_PROCESO"
        )

    if intento.fecha_inicio_envio is not None:
        raise ProcesamientoPagoError(
            "El inicio del envío ya fue registrado"
        )

    if intento.id_transaccion_getnet is not None:
        raise ProcesamientoPagoError(
            "El intento ya tiene una transacción Getnet"
        )

    if intento.monto != venta.total:
        raise ProcesamientoPagoError(
            "El monto no coincide con la venta"
        )

    # IMPORTANTE:
    # El ticket es obligatorio en esta etapa,
    # pero NO al reservar el intento.
    if (
        not isinstance(intento.ticket_number, str)
        or not intento.ticket_number.strip()
        or intento.ticket_number != intento.ticket_number.strip()
        or len(intento.ticket_number) > 24
    ):
        raise ProcesamientoPagoError(
            "No se puede iniciar el envío "
            "sin un ticket válido registrado"
        )

    intento.fecha_inicio_envio = datetime.now(
        timezone.utc
    )

    intento.detalle_estado = (
        "Inicio de envío registrado. "
        "No reenviar sin verificar el resultado."
    )

    db.flush()

    return intento


# --------------------------------------------------
# 4. REGISTRAR IDENTIFICADOR GETNET
# --------------------------------------------------

def registrar_transaccion_getnet(
    db: Session,
    intento_id: int,
    id_pos_txs: str
):
    """
    Asocia un identificador Getnet a un intento.

    No realiza cobros.
    No confirma aprobación de pagos.
    El llamador debe ejecutar db.commit().
    """

    if (
        not isinstance(id_pos_txs, str)
        or not id_pos_txs.isdigit()
        or len(id_pos_txs) > 150
    ):
        raise ProcesamientoPagoError(
            "El identificador Getnet no es válido"
        )

    referencia = db.get(IntentoPago, intento_id)

    if referencia is None:
        raise ProcesamientoPagoError(
            "Intento de pago no encontrado"
        )

    venta = db.scalar(
        select(Venta)
        .where(Venta.id == referencia.venta_id)
        .with_for_update()
    )

    if venta is None:
        raise ProcesamientoPagoError(
            "Venta asociada no encontrada"
        )

    intento = db.scalar(
        select(IntentoPago)
        .where(IntentoPago.id == intento_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if intento is None:
        raise ProcesamientoPagoError(
            "Intento de pago no encontrado"
        )

    if venta.estado != "PENDIENTE":
        raise ProcesamientoPagoError(
            "La venta no está pendiente"
        )

    if intento.estado not in (
        "EN_PROCESO",
        "VERIFICACION_PENDIENTE"
    ):
        raise ProcesamientoPagoError(
            "El intento no permite registrar "
            "una transacción Getnet"
        )

    if intento.fecha_inicio_envio is None:
        raise ProcesamientoPagoError(
            "El intento no tiene registrado "
            "el inicio del envío"
        )

    if id_pos_txs == "":
        raise ProcesamientoPagoError(
            "El identificador Getnet está vacío"
        )

    if intento.id_transaccion_getnet is not None:
        if intento.id_transaccion_getnet == id_pos_txs:
            return intento

        raise ProcesamientoPagoError(
            "El intento ya tiene otro identificador Getnet"
        )

    intento.id_transaccion_getnet = id_pos_txs

    # La aceptación de una solicitud SALE
    # NO significa que el pago esté aprobado.
    intento.estado = "VERIFICACION_PENDIENTE"

    intento.detalle_estado = (
        "Operación Getnet registrada. "
        "Pendiente de confirmar resultado del pago."
    )

    db.flush()

    return intento


# --------------------------------------------------
# 5. REGISTRAR TICKET DE PAGO
# --------------------------------------------------

def registrar_ticket_pago(
    db: Session,
    intento_id: int,
    ticket_number: str
):
    """
    Registra el ticket asociado a un intento
    antes del inicio del envío a Getnet.

    No realiza solicitudes HTTP.
    No confirma pagos.
    El llamador debe ejecutar db.commit()
    para guardar el cambio definitivamente.
    """

    if (
        not isinstance(ticket_number, str)
        or not ticket_number.strip()
        or ticket_number != ticket_number.strip()
        or len(ticket_number) > 24
    ):
        raise ProcesamientoPagoError(
            "El ticket debe tener entre 1 y 24 "
            "caracteres, sin espacios en los extremos"
        )

    referencia = db.get(IntentoPago, intento_id)

    if referencia is None:
        raise ProcesamientoPagoError(
            "Intento de pago no encontrado"
        )

    # Mantener el mismo orden de bloqueos:
    # primero venta, después intento.
    venta = db.scalar(
        select(Venta)
        .where(Venta.id == referencia.venta_id)
        .with_for_update()
    )

    if venta is None:
        raise ProcesamientoPagoError(
            "Venta asociada no encontrada"
        )

    intento = db.scalar(
        select(IntentoPago)
        .where(IntentoPago.id == intento_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if intento is None:
        raise ProcesamientoPagoError(
            "Intento de pago no encontrado"
        )

    if venta.estado != "PENDIENTE":
        raise ProcesamientoPagoError(
            "La venta no está pendiente"
        )

    if intento.estado != "EN_PROCESO":
        raise ProcesamientoPagoError(
            "El intento debe estar EN_PROCESO"
        )

    if intento.monto != venta.total:
        raise ProcesamientoPagoError(
            "El monto no coincide con la venta"
        )

    if intento.fecha_inicio_envio is not None:
        raise ProcesamientoPagoError(
            "No se puede modificar el ticket "
            "después de iniciar el envío"
        )

    if intento.id_transaccion_getnet is not None:
        raise ProcesamientoPagoError(
            "El intento ya tiene una transacción Getnet"
        )

    # Permitir repetir la operación con el mismo
    # ticket, pero nunca reemplazarlo por otro.
    if intento.ticket_number is not None:
        if intento.ticket_number == ticket_number:
            return intento

        raise ProcesamientoPagoError(
            "El intento ya tiene otro ticket registrado"
        )

    intento.ticket_number = ticket_number

    db.flush()

    return intento
