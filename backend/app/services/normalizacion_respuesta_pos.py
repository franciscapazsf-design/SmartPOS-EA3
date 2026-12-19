
class NormalizacionRespuestaPOSError(Exception):
    pass


def obtener_campo(datos, nombre, alternativo):
    """
    Obtiene un campo admitiendo dos variantes de nombre.
    Si aparecen ambas, deben ser identicas.
    """
    existe_normal = nombre in datos
    existe_alternativo = alternativo in datos

    if not existe_normal and not existe_alternativo:
        raise NormalizacionRespuestaPOSError(
            f"Falta el campo {nombre}"
        )

    if existe_normal and existe_alternativo:
        if (
            type(datos[nombre]) is not type(datos[alternativo])
            or datos[nombre] != datos[alternativo]
        ):
            raise NormalizacionRespuestaPOSError(
                f"Valores contradictorios para {nombre}"
            )

    if existe_normal:
        return datos[nombre]

    return datos[alternativo]


def normalizar_respuesta_pos(respuesta_getnet: dict):
    """
    Normaliza una respuesta GET_TRANSACTION (comando 99).

    Admite campos planos o anidados.
    Detecta contradicciones y tipos invalidos.

    No realiza solicitudes HTTP.
    No modifica PostgreSQL.
    No confirma pagos.
    """

    if not isinstance(respuesta_getnet, dict):
        raise NormalizacionRespuestaPOSError(
            "La respuesta Getnet no es valida"
        )

    if (
        type(respuesta_getnet.get("code")) is not int
        or respuesta_getnet["code"] != 1
        or respuesta_getnet.get("status") != "OK"
    ):
        raise NormalizacionRespuestaPOSError(
            "La consulta Getnet no fue exitosa"
        )

    datos = respuesta_getnet.get("data")

    if not isinstance(datos, dict):
        raise NormalizacionRespuestaPOSError(
            "La respuesta no contiene data valida"
        )

    id_getnet = datos.get("idPosTxs")

    if (
        type(id_getnet) is not int
        or id_getnet <= 0
    ):
        raise NormalizacionRespuestaPOSError(
            "El idPosTxs de la respuesta no es valido"
        )

    respuesta_anidada = datos.get("response")

    if respuesta_anidada is not None:
        if not isinstance(respuesta_anidada, dict):
            raise NormalizacionRespuestaPOSError(
                "El resultado POS anidado no es valido"
            )

        origen = respuesta_anidada
        formato = "ANIDADO"

    else:
        origen = datos
        formato = "PLANO"

    campos = (
        ("functionCode", "FunctionCode"),
        ("responseCode", "ResponseCode"),
        ("amount", "Amount"),
        ("ticket", "Ticket"),
    )

    valores = {}

    for nombre, alternativo in campos:
        valor = obtener_campo(
            origen,
            nombre,
            alternativo,
        )

        # Si tambien existe en el nivel plano,
        # debe coincidir con el valor anidado.
        if formato == "ANIDADO":
            if nombre in datos or alternativo in datos:
                valor_plano = obtener_campo(
                    datos,
                    nombre,
                    alternativo,
                )

                if (
                    type(valor_plano) is not type(valor)
                    or valor_plano != valor
                ):
                    raise NormalizacionRespuestaPOSError(
                        f"Campo contradictorio: {nombre}"
                    )

        valores[nombre] = valor

    if (
        type(valores["functionCode"]) is not int
        or valores["functionCode"] != 100
    ):
        raise NormalizacionRespuestaPOSError(
            "La operacion no corresponde a SALE"
        )

    if type(valores["responseCode"]) is not int:
        raise NormalizacionRespuestaPOSError(
            "El codigo de respuesta POS no es valido"
        )

    if (
        type(valores["amount"]) is not int
        or valores["amount"] <= 0
    ):
        raise NormalizacionRespuestaPOSError(
            "El monto POS no es valido"
        )

    ticket = valores["ticket"]

    if (
        not isinstance(ticket, str)
        or not ticket
        or ticket != ticket.strip()
        or len(ticket) > 24
    ):
        raise NormalizacionRespuestaPOSError(
            "El ticket POS no es valido"
        )

    return {
        "formato": formato,
        "idPosTxs": id_getnet,
        "functionCode": valores["functionCode"],
        "responseCode": valores["responseCode"],
        "amount": valores["amount"],
        "ticket": ticket,
        "requiere_validacion": True,
        "pago_aprobado": False,
    }
