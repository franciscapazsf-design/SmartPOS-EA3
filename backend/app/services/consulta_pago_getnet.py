
from sqlalchemy.orm import Session

from app.models.venta import Venta
from app.models.intento_pago import IntentoPago

from app.services.getnet import (
    consultar_transaccion_getnet,
)

from app.services.validacion_pago_getnet import (
    validar_resultado_pago_getnet,
    ValidacionPagoGetnetError,
)


class ConsultaPagoGetnetError(Exception):
    pass


def consultar_pago_pendiente(
    db: Session,
    intento_id: int,
):
    """
    Consulta una operacion Getnet previamente registrada.

    No envia SALE.
    No modifica PostgreSQL.
    No marca ventas como pagadas.
    No autoriza reenvios automaticos.
    """

    # 1. Validar identificador del intento.
    if (
        not isinstance(intento_id, int)
        or isinstance(intento_id, bool)
        or intento_id <= 0
    ):
        raise ConsultaPagoGetnetError(
            "Identificador de intento no valido"
        )

    # 2. Recuperar intento y venta.
    intento = db.get(IntentoPago, intento_id)

    if intento is None:
        raise ConsultaPagoGetnetError(
            "Intento de pago no encontrado"
        )

    venta = db.get(Venta, intento.venta_id)

    if venta is None:
        raise ConsultaPagoGetnetError(
            "Venta asociada no encontrada"
        )

    # 3. Validar estados.
    if venta.estado != "PENDIENTE":
        raise ConsultaPagoGetnetError(
            "La venta no esta pendiente"
        )

    if intento.estado != "VERIFICACION_PENDIENTE":
        raise ConsultaPagoGetnetError(
            "El intento no esta pendiente de verificacion"
        )

    # 4. Validar coherencia del monto.
    if intento.monto != venta.total:
        raise ConsultaPagoGetnetError(
            "El monto no coincide con la venta"
        )

    # 5. Validar identificador Getnet.
    id_getnet = intento.id_transaccion_getnet

    id_getnet_valido = (
        isinstance(id_getnet, str)
        and 0 < len(id_getnet) <= 150
        and id_getnet.isascii()
        and id_getnet.isdecimal()
        and int(id_getnet) > 0
    )

    if not id_getnet_valido:
        raise ConsultaPagoGetnetError(
            "El intento no tiene un idPosTxs valido. "
            "La operacion requiere investigacion."
        )

    # 6. Verificar evidencia del inicio del envio.
    if intento.fecha_inicio_envio is None:
        raise ConsultaPagoGetnetError(
            "No existe registro de inicio del envio"
        )

    # 7. Validar ticket persistido.
    ticket = intento.ticket_number

    if (
        not isinstance(ticket, str)
        or not ticket
        or ticket != ticket.strip()
        or len(ticket) > 24
    ):
        raise ConsultaPagoGetnetError(
            "El intento no tiene un ticket valido "
            "registrado en PostgreSQL"
        )

    # 8. Consultar una transaccion ya identificada.
    # Esta operacion NO envia una nueva venta.
    respuesta = consultar_transaccion_getnet(
        id_getnet
    )

    # 9. Validaciones preliminares.
    try:
        validacion = validar_resultado_pago_getnet(
            respuesta_getnet=respuesta,
            id_pos_txs_esperado=id_getnet,
            monto_esperado=intento.monto,
            ticket_esperado=ticket,
        )

    except ValidacionPagoGetnetError as error:
        raise ConsultaPagoGetnetError(
            "No fue posible validar la operacion: "
            f"{error}"
        ) from error

    # 10. Devolver resultado sin aprobar el pago.
    return {
        "venta_id": venta.id,
        "intento_id": intento.id,
        "monto_esperado": intento.monto,
        "ticket": ticket,
        "id_pos_txs": id_getnet,
        "respuesta_getnet": respuesta,
        "validacion": validacion,
        "pago_aprobado": False,
        "requiere_validacion_final": True,
        "estado_venta": venta.estado,
    }
