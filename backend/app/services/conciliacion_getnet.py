
class ConciliacionGetnetError(Exception):
    pass


def obtener_campo(respuesta, nombre_minuscula, nombre_mayuscula):
    """
    Admite las dos variantes de nombre del campo.

    Si ambas aparecen, deben contener el mismo valor.
    """

    existe_minuscula = nombre_minuscula in respuesta
    existe_mayuscula = nombre_mayuscula in respuesta

    if not existe_minuscula and not existe_mayuscula:
        raise ConciliacionGetnetError(
            f"Falta el campo {nombre_minuscula}"
        )

    if existe_minuscula and existe_mayuscula:
        if respuesta[nombre_minuscula] != respuesta[nombre_mayuscula]:
            raise ConciliacionGetnetError(
                f"Valores contradictorios para {nombre_minuscula}"
            )

    if existe_minuscula:
        return respuesta[nombre_minuscula]

    return respuesta[nombre_mayuscula]


def validar_venta_aprobada(
    respuesta_getnet: dict,
    monto_esperado: int,
    ticket_esperado: str = None,
):
    """
    Validación preliminar de una respuesta SALE.

    No realiza cobros.
    No modifica PostgreSQL.
    No descuenta inventario.

    La respuesta real de Getnet UAT deberá
    confirmarse antes de habilitar la aprobación
    automática de ventas.
    """

    if not isinstance(respuesta_getnet, dict):
        raise ConciliacionGetnetError(
            "La respuesta Getnet no es válida"
        )

    if (
        type(monto_esperado) is not int
        or monto_esperado <= 0
    ):
        raise ConciliacionGetnetError(
            "El monto esperado no es válido"
        )

    if (
        respuesta_getnet.get("code") != 1
        or respuesta_getnet.get("status") != "OK"
    ):
        raise ConciliacionGetnetError(
            "La consulta Getnet no fue exitosa"
        )

    datos = respuesta_getnet.get("data")

    if not isinstance(datos, dict):
        raise ConciliacionGetnetError(
            "La respuesta no contiene datos válidos"
        )

    respuesta_pos = datos.get("response")

    if not isinstance(respuesta_pos, dict):
        raise ConciliacionGetnetError(
            "La respuesta no contiene datos del POS"
        )

    codigo_funcion = obtener_campo(
        respuesta_pos,
        "functionCode",
        "FunctionCode",
    )

    if type(codigo_funcion) is not int or codigo_funcion != 100:
        raise ConciliacionGetnetError(
            "La operación consultada no es una venta SALE"
        )

    codigo_respuesta = obtener_campo(
        respuesta_pos,
        "responseCode",
        "ResponseCode",
    )

    if type(codigo_respuesta) is not int or codigo_respuesta != 0:
        raise ConciliacionGetnetError(
            "La venta no figura como aprobada"
        )

    monto_respuesta = obtener_campo(
        respuesta_pos,
        "amount",
        "Amount",
    )

    if (
        type(monto_respuesta) is not int
        or monto_respuesta != monto_esperado
    ):
        raise ConciliacionGetnetError(
            "El monto no coincide con la venta"
        )

    if ticket_esperado is not None:
        if (
            not isinstance(ticket_esperado, str)
            or not ticket_esperado
            or ticket_esperado != ticket_esperado.strip()
        ):
            raise ConciliacionGetnetError(
                "El ticket esperado no es válido"
            )

        ticket_respuesta = obtener_campo(
            respuesta_pos,
            "ticket",
            "Ticket",
        )

        if (
            not isinstance(ticket_respuesta, str)
            or ticket_respuesta != ticket_esperado
        ):
            raise ConciliacionGetnetError(
                "El ticket no coincide con la venta"
            )

    return True
