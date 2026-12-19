
from app.database import SessionLocal

from app.services.inicio_pago_getnet import (
    iniciar_pago_getnet
)

from app.services.getnet import (
    enviar_venta_getnet,
    GetnetResultadoIncierto
)

from app.services.procesamiento_pagos import (
    registrar_transaccion_getnet,
    marcar_verificacion_pendiente
)


class CoordinadorPagoGetnetError(Exception):
    pass


class PagoGetnetIncierto(CoordinadorPagoGetnetError):
    """
    El pago podría haber llegado a Getnet.

    No se debe reenviar automáticamente.
    """


def ejecutar_pago_getnet(
    intento_id: int,
    permitir_envio_real: bool = False
):
    """
    Coordina el envío de una venta Getnet.

    No marca la venta como pagada.
    No reintenta solicitudes SALE.
    """

    if permitir_envio_real is not True:
        raise CoordinadorPagoGetnetError(
            "Envío real deshabilitado. "
            "No se ha realizado ningún cobro."
        )

    # 1. Guardar el inicio antes de enviar.
    with SessionLocal() as db:
        inicio = iniciar_pago_getnet(
            db,
            intento_id
        )

    solicitud = inicio["solicitud"]

    # 2. Realizar una sola solicitud SALE.
    try:
        resultado = enviar_venta_getnet(
            solicitud
        )

    except GetnetResultadoIncierto as error:
        # No sabemos si Getnet recibió la venta.
        # El inicio ya está confirmado en PostgreSQL.
        try:
            with SessionLocal() as db:
                marcar_verificacion_pendiente(
                    db,
                    intento_id
                )
                db.commit()

        except Exception as error_db:
            raise PagoGetnetIncierto(
                "Resultado Getnet incierto y no fue "
                "posible actualizar PostgreSQL. "
                "NO reenviar la venta. "
                f"Intento: {intento_id}. "
                f"Error de persistencia: {error_db}"
            ) from error_db

        raise PagoGetnetIncierto(
            "Resultado Getnet incierto. "
            "El intento requiere verificación. "
            "NO reenviar la venta."
        ) from error

    # 3. Conservar el identificador devuelto.
    id_pos_txs = str(resultado["id_pos_txs"])

    try:
        with SessionLocal() as db:
            registrar_transaccion_getnet(
                db,
                intento_id,
                id_pos_txs
            )
            db.commit()

    except Exception as error_db:
        # La solicitud ya pudo llegar al POS.
        # No volver a ejecutar SALE.
        raise PagoGetnetIncierto(
            "Getnet aceptó la solicitud, pero falló "
            "el registro de la transacción. "
            "NO reenviar la venta. "
            f"Intento: {intento_id}. "
            f"idPosTxs recibido: {id_pos_txs}. "
            f"Error: {error_db}"
        ) from error_db

    return {
        "venta_id": inicio["venta_id"],
        "intento_id": intento_id,
        "ticket": inicio["ticket"],
        "monto": inicio["monto"],
        "id_pos_txs": id_pos_txs,
        "solicitud_aceptada": True,
        "pago_aprobado": False,
        "resultado_pago": "PENDIENTE",
        "requiere_verificacion": True
    }
