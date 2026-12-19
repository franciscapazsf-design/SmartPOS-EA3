
from sqlalchemy.orm import Session

from app.models.venta import Venta
from app.models.intento_pago import IntentoPago

from app.services.consulta_transaccion_pos import (
    consultar_transaccion_pos,
    ConsultaTransaccionPOSError,
)

from app.services.validacion_consulta_pos import (
    validar_consulta_pos,
    ValidacionConsultaPOSError,
)

from app.services.validacion_datos_venta_pos import (
    validar_datos_venta_pos,
    ValidacionDatosVentaPOSError,
)


class ConciliacionPagoPOSError(Exception):
    pass


def conciliar_pago_pendiente_pos(
    db: Session,
    intento_id: int,
):
    """
    Consulta una transaccion previamente registrada
    mediante GET_TRANSACTION (comando 99).

    Compara la respuesta POS con los datos
    persistidos del intento y su venta.

    No envia SALE.
    No realiza escrituras en PostgreSQL.
    No marca ventas como pagadas.
    No autoriza reenvios automaticos.
    """

    # 1. Validar identificador del intento.
    if (
        type(intento_id) is not int
        or intento_id <= 0
    ):
        raise ConciliacionPagoPOSError(
            "Identificador de intento no valido"
        )

    # 2. Recuperar intento de pago.
    intento = db.get(IntentoPago, intento_id)

    if intento is None:
        raise ConciliacionPagoPOSError(
            "Intento de pago no encontrado"
        )

    # 3. Recuperar venta asociada.
    venta = db.get(Venta, intento.venta_id)

    if venta is None:
        raise ConciliacionPagoPOSError(
            "Venta asociada no encontrada"
        )

    # 4. Comprobar estados pendientes.
    if venta.estado != "PENDIENTE":
        raise ConciliacionPagoPOSError(
            "La venta no esta pendiente"
        )

    if intento.estado != "VERIFICACION_PENDIENTE":
        raise ConciliacionPagoPOSError(
            "El intento no esta pendiente de verificacion"
        )

    # 5. Validar montos persistidos.
    if (
        type(venta.total) is not int
        or venta.total <= 0
        or type(intento.monto) is not int
        or intento.monto <= 0
        or venta.total != intento.monto
    ):
        raise ConciliacionPagoPOSError(
            "El monto del intento no coincide "
            "con la venta"
        )

    # 6. Validar identificador Getnet persistido.
    id_getnet = intento.id_transaccion_getnet

    id_valido = (
        isinstance(id_getnet, str)
        and 0 < len(id_getnet) <= 150
        and id_getnet.isascii()
        and id_getnet.isdecimal()
        and int(id_getnet) > 0
    )

    if not id_valido:
        raise ConciliacionPagoPOSError(
            "El intento no tiene un idPosTxs valido. "
            "La operacion requiere investigacion."
        )

    # 7. Exigir evidencia del inicio del envio.
    if intento.fecha_inicio_envio is None:
        raise ConciliacionPagoPOSError(
            "No existe registro de inicio del envio"
        )

    # 8. Validar ticket persistido.
    ticket = intento.ticket_number

    if (
        not isinstance(ticket, str)
        or not ticket
        or ticket != ticket.strip()
        or len(ticket) > 24
    ):
        raise ConciliacionPagoPOSError(
            "El intento no tiene un ticket valido "
            "registrado en PostgreSQL"
        )

    # 9. Consultar transaccion ya identificada.
    # El comando 99 no genera una nueva venta.
    try:
        respuesta = consultar_transaccion_pos(
            id_getnet
        )

    except ConsultaTransaccionPOSError as error:
        raise ConciliacionPagoPOSError(
            "No fue posible consultar el POS: "
            f"{error}"
        ) from error

    # 10. Validar identidad y normalizar.
    try:
        resultado_consulta = validar_consulta_pos(
            respuesta_getnet=respuesta,
            id_pos_txs_esperado=id_getnet,
        )

    except ValidacionConsultaPOSError as error:
        raise ConciliacionPagoPOSError(
            "Respuesta POS invalida: "
            f"{error}"
        ) from error

    # 11. Comparar monto y ticket con PostgreSQL.
    try:
        validacion = validar_datos_venta_pos(
            resultado_consulta=resultado_consulta,
            monto_esperado=intento.monto,
            ticket_esperado=ticket,
        )

    except ValidacionDatosVentaPOSError as error:
        raise ConciliacionPagoPOSError(
            "Los datos POS no coinciden: "
            f"{error}"
        ) from error

    # 12. Resultado preliminar.
    # NO se modifica el estado de la venta.
    return {
        "venta_id": venta.id,
        "intento_id": intento.id,
        "id_pos_txs": id_getnet,
        "monto_esperado": intento.monto,
        "ticket_esperado": ticket,
        "formato_respuesta": resultado_consulta["formato"],
        "response_code": resultado_consulta["responseCode"],
        "identidad_validada": True,
        "monto_validado": validacion["monto_validado"],
        "ticket_validado": validacion["ticket_validado"],
        "estado_venta": venta.estado,
        "estado_intento": intento.estado,
        "requiere_validacion_final": True,
        "pago_aprobado": False,
        "puede_marcar_venta_pagada": False,
    }
