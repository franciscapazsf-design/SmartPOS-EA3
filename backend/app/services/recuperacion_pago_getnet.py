
from sqlalchemy.orm import Session

from app.models.venta import Venta
from app.models.intento_pago import IntentoPago


class RecuperacionPagoGetnetError(Exception):
    pass


def consultar_recuperacion_pago(
    db: Session,
    intento_id: int
):
    """
    Evalua el estado de recuperacion de un intento.

    No modifica PostgreSQL.
    No realiza solicitudes HTTP.
    No autoriza reenvios automaticos.
    No confirma pagos.
    """

    if (
        not isinstance(intento_id, int)
        or isinstance(intento_id, bool)
        or intento_id <= 0
    ):
        raise RecuperacionPagoGetnetError(
            "Identificador de intento no valido"
        )

    intento = db.get(IntentoPago, intento_id)

    if intento is None:
        raise RecuperacionPagoGetnetError(
            "Intento de pago no encontrado"
        )

    venta = db.get(Venta, intento.venta_id)

    if venta is None:
        raise RecuperacionPagoGetnetError(
            "Venta asociada no encontrada"
        )

    envio_iniciado = (
        intento.fecha_inicio_envio is not None
    )

    id_getnet = intento.id_transaccion_getnet

    # El identificador debe contener solamente
    # digitos ASCII y representar un entero positivo.
    tiene_transaccion = (
        isinstance(id_getnet, str)
        and len(id_getnet) <= 150
        and id_getnet.isascii()
        and id_getnet.isdecimal()
        and int(id_getnet) > 0
    )

    id_getnet_inconsistente = (
        id_getnet is not None
        and not tiene_transaccion
    )

    monto_coincide = (
        intento.monto == venta.total
    )

    venta_pendiente = (
        venta.estado == "PENDIENTE"
    )

    intento_en_proceso = (
        intento.estado == "EN_PROCESO"
    )

    requiere_verificacion = (
        intento.estado == "VERIFICACION_PENDIENTE"
        or envio_iniciado
        or id_getnet is not None
    )

    puede_iniciar = (
        venta_pendiente
        and monto_coincide
        and intento.estado == "CREADO"
        and not envio_iniciado
        and id_getnet is None
        and intento.ticket_number is None
    )

    # Prioridad de decisiones:
    # 1. Estado de venta
    # 2. Coherencia de monto
    # 3. Identificador Getnet
    # 4. Evidencia del inicio de envio
    # 5. Estado del intento

    if not venta_pendiente:
        accion_recomendada = (
            "REVISAR_ESTADO_VENTA"
        )

    elif not monto_coincide:
        accion_recomendada = (
            "REVISAR_INCONSISTENCIA_MONTO"
        )

    elif id_getnet_inconsistente:
        accion_recomendada = (
            "REVISAR_ID_GETNET_INVALIDO"
        )

    elif tiene_transaccion and not envio_iniciado:
        accion_recomendada = (
            "REVISAR_INCONSISTENCIA_ENVIO"
        )

    elif tiene_transaccion:
        accion_recomendada = (
            "CONSULTAR_RESULTADO_GETNET"
        )

    elif requiere_verificacion:
        accion_recomendada = (
            "REVISAR_OPERACION_INCIERTA"
        )

    elif intento_en_proceso:
        accion_recomendada = (
            "REVISAR_INTENTO_EN_PROCESO"
        )

    elif puede_iniciar:
        accion_recomendada = (
            "PREPARAR_NUEVO_INICIO"
        )

    else:
        accion_recomendada = (
            "REVISAR_ESTADO"
        )

    return {
        "venta_id": venta.id,
        "intento_id": intento.id,
        "estado_venta": venta.estado,
        "estado_intento": intento.estado,
        "ticket": intento.ticket_number,
        "id_transaccion_getnet": id_getnet,
        "inicio_envio_registrado": envio_iniciado,
        "id_getnet_valido": tiene_transaccion,
        "monto_coincide": monto_coincide,
        "requiere_verificacion": requiere_verificacion,
        "puede_iniciar": puede_iniciar,
        "reenvio_automatico_permitido": False,
        "puede_marcar_venta_pagada": False,
        "accion_recomendada": accion_recomendada,
    }
