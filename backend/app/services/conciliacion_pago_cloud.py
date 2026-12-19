
from sqlalchemy.orm import Session

from app.models.venta import Venta
from app.models.intento_pago import IntentoPago

from app.services.getnet import (
    consultar_transaccion_getnet,
    GetnetError,
)

from app.services.normalizacion_respuesta_cloud import (
    normalizar_respuesta_cloud,
    NormalizacionRespuestaCloudError,
)


class ConciliacionPagoCloudError(Exception):
    pass


def conciliar_pago_pendiente_cloud(
    db: Session,
    intento_id: int,
):
    """
    Concilia una transacción previamente registrada
    en Getnet Cloud.

    No ejecuta SALE.
    No modifica PostgreSQL.
    No confirma ni rechaza pagos automáticamente.
    No autoriza reenvíos automáticos.
    """

    # 1. Validar identificador.
    if type(intento_id) is not int or intento_id <= 0:
        raise ConciliacionPagoCloudError(
            "Identificador de intento no válido"
        )

    # 2. Recuperar intento y venta.
    intento = db.get(IntentoPago, intento_id)

    if intento is None:
        raise ConciliacionPagoCloudError(
            "Intento de pago no encontrado"
        )

    venta = db.get(Venta, intento.venta_id)

    if venta is None:
        raise ConciliacionPagoCloudError(
            "Venta asociada no encontrada"
        )

    # 3. Validar estados.
    if venta.estado != "PENDIENTE":
        raise ConciliacionPagoCloudError(
            "La venta no está pendiente"
        )

    if intento.estado != "VERIFICACION_PENDIENTE":
        raise ConciliacionPagoCloudError(
            "El intento no está pendiente de verificación"
        )

    # 4. Validar monto persistido.
    if (
        type(venta.total) is not int
        or venta.total <= 0
        or type(intento.monto) is not int
        or intento.monto <= 0
        or intento.monto != venta.total
    ):
        raise ConciliacionPagoCloudError(
            "El monto del intento no coincide con la venta"
        )

    # 5. Validar identificador Getnet.
    id_getnet = intento.id_transaccion_getnet

    if (
        not isinstance(id_getnet, str)
        or not id_getnet
        or len(id_getnet) > 150
        or not id_getnet.isascii()
        or not id_getnet.isdecimal()
        or int(id_getnet) <= 0
    ):
        raise ConciliacionPagoCloudError(
            "El identificador Getnet no es válido"
        )

    # 6. Exigir evidencia de inicio del envío.
    if intento.fecha_inicio_envio is None:
        raise ConciliacionPagoCloudError(
            "No existe evidencia del inicio del envío"
        )

    # 7. Validar ticket persistido.
    ticket_esperado = intento.ticket_number

    if (
        not isinstance(ticket_esperado, str)
        or not ticket_esperado
        or ticket_esperado != ticket_esperado.strip()
        or len(ticket_esperado) > 24
    ):
        raise ConciliacionPagoCloudError(
            "El ticket persistido no es válido"
        )

    # 8. Consultar la transacción existente.
    # GET no inicia una venta nueva.
    try:
        respuesta = consultar_transaccion_getnet(
            id_getnet
        )
    except GetnetError as error:
        raise ConciliacionPagoCloudError(
            "No fue posible consultar Getnet Cloud. "
            "El resultado sigue sin confirmarse. "
            "No reenviar SALE automáticamente."
        ) from error

    # 9. Validar identidad de la respuesta Cloud.
    if not isinstance(respuesta, dict):
        raise ConciliacionPagoCloudError(
            "La respuesta Cloud no tiene un formato válido"
        )

    identidad_validada = False

    codigo_cloud = respuesta.get("code")
    estado_cloud = respuesta.get("status")

    if (
        str(codigo_cloud) == "1"
        and estado_cloud == "OK"
    ):
        datos = respuesta.get("data")

        if not isinstance(datos, dict):
            raise ConciliacionPagoCloudError(
                "Respuesta Cloud sin datos de identidad"
            )

        custom_id_esperado = (
            f"SP-V{venta.id}-I{intento.id}"
        )

        if (
            str(datos.get("idPosTxs")) != id_getnet
            or datos.get("customId") != custom_id_esperado
        ):
            raise ConciliacionPagoCloudError(
                "La identidad de la transacción Cloud "
                "no coincide con la venta y el intento"
            )

        respuesta_pos = datos.get("response")

        if not isinstance(respuesta_pos, dict):
            raise ConciliacionPagoCloudError(
                "Respuesta Cloud sin detalle de operación"
            )

        if str(respuesta_pos.get("functionCode")) != "100":
            raise ConciliacionPagoCloudError(
                "La operación Cloud no corresponde a SALE"
            )

        identidad_validada = True

    # 10. Normalizar respuesta.
    try:
        resultado = normalizar_respuesta_cloud(
            respuesta
        )
    except NormalizacionRespuestaCloudError as error:
        raise ConciliacionPagoCloudError(
            f"Respuesta Cloud no válida: {error}"
        ) from error

    estado = resultado["estado"]

    # 11. Impedir resultados finales sin identidad.
    if estado in (
        "APROBADO",
        "RECHAZADO",
        "CANCELADO",
    ) and not identidad_validada:
        raise ConciliacionPagoCloudError(
            "No se puede aceptar un resultado final "
            "sin validar la identidad de Getnet"
        )

    # 12. Mantener estados no concluyentes.
    if estado == "EN_PROCESO":
        return {
            "venta_id": venta.id,
            "intento_id": intento.id,
            "id_pos_txs": id_getnet,
            "estado_consulta": "EN_PROCESO",
            "pago_aprobado": False,
            "puede_marcar_venta_pagada": False,
            "reenvio_automatico_permitido": False,
            "requiere_revision": False,
        }

    if estado in (
        "ERROR_CONSULTA",
        "RESULTADO_INCIERTO",
        "NO_ENCONTRADA",
    ):
        return {
            "venta_id": venta.id,
            "intento_id": intento.id,
            "id_pos_txs": id_getnet,
            "estado_consulta": estado,
            "mensaje": resultado.get("mensaje_cloud"),
            "pago_aprobado": False,
            "puede_marcar_venta_pagada": False,
            "reenvio_automatico_permitido": False,
            "requiere_revision": True,
        }

    # 13. Validar monto y ticket del resultado final.
    monto_recibido = resultado.get("monto")
    ticket_recibido = resultado.get("ticket")

    if (
        type(monto_recibido) is not int
        or monto_recibido <= 0
        or monto_recibido != intento.monto
    ):
        raise ConciliacionPagoCloudError(
            "El monto de Cloud no coincide con el intento"
        )

    if (
        not isinstance(ticket_recibido, str)
        or ticket_recibido != ticket_esperado
    ):
        raise ConciliacionPagoCloudError(
            "El ticket de Cloud no coincide con el intento"
        )

    # 14. Devolver resultado preliminar.
    # No cambiar estados ni confirmar el pago aquí.
    aprobado_segun_pos = estado == "APROBADO"

    return {
        "venta_id": venta.id,
        "intento_id": intento.id,
        "id_pos_txs": id_getnet,
        "estado_consulta": "FINALIZADA",
        "resultado_pos": estado,
        "response_code": resultado.get("response_code"),
        "response_message": resultado.get(
            "response_message"
        ),
        "monto_validado": True,
        "ticket_validado": True,
        "identidad_consulta_vinculada": identidad_validada,
        "resultado_pos_aprobatorio": aprobado_segun_pos,
        "pago_aprobado": False,
        "puede_marcar_venta_pagada": False,
        "reenvio_automatico_permitido": False,
        "requiere_confirmacion_final": True,
    }
