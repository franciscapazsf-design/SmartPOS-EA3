
from sqlalchemy.orm import Session

from app.models.venta import Venta
from app.models.intento_pago import IntentoPago

from app.services.ventas_getnet import (
    preparar_venta_getnet
)

from app.services.referencia_getnet import (
    validar_referencia_venta
)


class SolicitudPagoGetnetError(Exception):
    pass


def preparar_solicitud_intento(
    db: Session,
    intento_id: int
):
    """
    Prepara una solicitud SALE usando los datos
    registrados en PostgreSQL.

    No envía solicitudes HTTP.
    No modifica la base de datos.
    No confirma pagos.
    """

    intento = db.get(IntentoPago, intento_id)

    if intento is None:
        raise SolicitudPagoGetnetError(
            "Intento de pago no encontrado"
        )

    venta = db.get(Venta, intento.venta_id)

    if venta is None:
        raise SolicitudPagoGetnetError(
            "Venta asociada no encontrada"
        )

    if venta.estado != "PENDIENTE":
        raise SolicitudPagoGetnetError(
            "La venta no está pendiente"
        )

    if intento.estado != "EN_PROCESO":
        raise SolicitudPagoGetnetError(
            "El intento debe estar EN_PROCESO"
        )

    if intento.monto != venta.total:
        raise SolicitudPagoGetnetError(
            "El monto no coincide con la venta"
        )

    if (
        not isinstance(intento.ticket_number, str)
        or not intento.ticket_number.strip()
        or intento.ticket_number != intento.ticket_number.strip()
        or len(intento.ticket_number) > 24
    ):
        raise SolicitudPagoGetnetError(
            "El intento no tiene un ticket válido"
        )

    if intento.fecha_inicio_envio is not None:
        raise SolicitudPagoGetnetError(
            "El intento ya tiene registrado "
            "el inicio del envío"
        )

    if intento.id_transaccion_getnet is not None:
        raise SolicitudPagoGetnetError(
            "El intento ya tiene una transacción Getnet"
        )

    # Preparar solicitud con los valores
    # recuperados desde PostgreSQL.
    solicitud = preparar_venta_getnet(
        monto=intento.monto,
        numero_ticket=intento.ticket_number,
        numero_venta=venta.id,
        numero_intento=intento.id
    )

    # Comprobar que no existan diferencias
    # entre la solicitud y los registros.
    validar_referencia_venta(
        solicitud=solicitud,
        numero_venta=venta.id,
        numero_intento=intento.id,
        monto_esperado=intento.monto,
        ticket_esperado=intento.ticket_number
    )

    return solicitud
