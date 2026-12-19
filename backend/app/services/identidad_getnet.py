
class IdentidadGetnetError(Exception):
    pass


def validar_identidad_transaccion(
    respuesta_getnet: dict,
    id_pos_txs_esperado: str,
):
    """
    Comprueba que la respuesta Getnet corresponde
    al identificador de transaccion esperado.

    No confirma la aprobacion de un pago.
    No realiza solicitudes HTTP.
    No modifica PostgreSQL.
    """

    # 1. Validar identificador esperado.
    id_esperado_valido = (
        isinstance(id_pos_txs_esperado, str)
        and 0 < len(id_pos_txs_esperado) <= 150
        and id_pos_txs_esperado.isascii()
        and id_pos_txs_esperado.isdecimal()
        and int(id_pos_txs_esperado) > 0
    )

    if not id_esperado_valido:
        raise IdentidadGetnetError(
            "El ID esperado no es valido"
        )

    # 2. Validar respuesta general.
    if not isinstance(respuesta_getnet, dict):
        raise IdentidadGetnetError(
            "La respuesta Getnet no es valida"
        )

    if (
        type(respuesta_getnet.get("code")) is not int
        or respuesta_getnet["code"] != 1
        or respuesta_getnet.get("status") != "OK"
    ):
        raise IdentidadGetnetError(
            "La consulta Getnet no fue exitosa"
        )

    # 3. Recuperar datos.
    datos = respuesta_getnet.get("data")

    if not isinstance(datos, dict):
        raise IdentidadGetnetError(
            "La respuesta no contiene data valida"
        )

    id_recibido = datos.get("idPosTxs")

    # 4. Validar identificador recibido.
    if type(id_recibido) is int:
        id_recibido_valido = id_recibido > 0

    elif isinstance(id_recibido, str):
        id_recibido_valido = (
            0 < len(id_recibido) <= 150
            and id_recibido.isascii()
            and id_recibido.isdecimal()
            and int(id_recibido) > 0
        )

    else:
        id_recibido_valido = False

    if not id_recibido_valido:
        raise IdentidadGetnetError(
            "Getnet no devolvio un ID valido"
        )

    # 5. Comparar identificadores.
    # Se mantiene comparacion textual estricta
    # para no aceptar representaciones diferentes.
    if str(id_recibido) != id_pos_txs_esperado:
        raise IdentidadGetnetError(
            "La respuesta corresponde a "
            "otra transaccion Getnet"
        )

    return True
