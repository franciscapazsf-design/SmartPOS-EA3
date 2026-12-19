
from app.services.normalizacion_respuesta_pos import (
    normalizar_respuesta_pos,
    NormalizacionRespuestaPOSError,
)

from app.services.identidad_getnet import (
    validar_identidad_transaccion,
    IdentidadGetnetError,
)


class ValidacionConsultaPOSError(Exception):
    pass


def validar_consulta_pos(
    respuesta_getnet: dict,
    id_pos_txs_esperado: str,
):
    """
    Valida una respuesta previamente obtenida
    mediante GET_TRANSACTION (comando 99).

    Comprueba:
    - Estructura y campos POS.
    - Identidad de la transaccion.
    - Consistencia del identificador.

    No realiza solicitudes HTTP.
    No modifica PostgreSQL.
    No confirma pagos.
    """

    # 1. Validar identidad contra el ID esperado.
    try:
        validar_identidad_transaccion(
            respuesta_getnet=respuesta_getnet,
            id_pos_txs_esperado=id_pos_txs_esperado,
        )

    except IdentidadGetnetError as error:
        raise ValidacionConsultaPOSError(
            f"Identidad Getnet invalida: {error}"
        ) from error

    # 2. Normalizar la respuesta POS.
    try:
        resultado = normalizar_respuesta_pos(
            respuesta_getnet
        )

    except NormalizacionRespuestaPOSError as error:
        raise ValidacionConsultaPOSError(
            f"Respuesta POS invalida: {error}"
        ) from error

    # 3. Verificacion defensiva adicional.
    if (
        str(resultado["idPosTxs"])
        != id_pos_txs_esperado
    ):
        raise ValidacionConsultaPOSError(
            "El identificador normalizado "
            "no coincide con el esperado"
        )

    # 4. Devolver datos normalizados.
    # La consulta no equivale a un pago confirmado.
    return {
        "identidad_validada": True,
        "formato": resultado["formato"],
        "idPosTxs": resultado["idPosTxs"],
        "functionCode": resultado["functionCode"],
        "responseCode": resultado["responseCode"],
        "amount": resultado["amount"],
        "ticket": resultado["ticket"],
        "requiere_validacion": True,
        "pago_aprobado": False,
        "puede_marcar_venta_pagada": False,
    }
