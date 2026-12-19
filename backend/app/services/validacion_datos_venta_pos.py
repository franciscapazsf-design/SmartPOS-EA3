
class ValidacionDatosVentaPOSError(Exception):
    pass


def validar_datos_venta_pos(
    resultado_consulta: dict,
    monto_esperado: int,
    ticket_esperado: str,
):
    """
    Compara el monto y ticket POS con los
    valores esperados de la operacion.

    El llamador debe obtener los valores
    esperados desde registros confiables.

    No realiza solicitudes HTTP.
    No modifica PostgreSQL.
    No confirma pagos.
    """

    if not isinstance(resultado_consulta, dict):
        raise ValidacionDatosVentaPOSError(
            "El resultado POS no es valido"
        )

    # 1. Validar monto esperado.
    if (
        type(monto_esperado) is not int
        or monto_esperado <= 0
    ):
        raise ValidacionDatosVentaPOSError(
            "El monto esperado no es valido"
        )

    # 2. Validar ticket esperado.
    if (
        not isinstance(ticket_esperado, str)
        or not ticket_esperado
        or ticket_esperado != ticket_esperado.strip()
        or len(ticket_esperado) > 24
    ):
        raise ValidacionDatosVentaPOSError(
            "El ticket esperado no es valido"
        )

    # 3. Exigir validacion previa de identidad.
    if resultado_consulta.get("identidad_validada") is not True:
        raise ValidacionDatosVentaPOSError(
            "La identidad Getnet no fue validada"
        )

    # 4. Comprobar que no exista aprobacion previa.
    if (
        resultado_consulta.get("pago_aprobado") is not False
        or resultado_consulta.get(
            "puede_marcar_venta_pagada"
        ) is not False
    ):
        raise ValidacionDatosVentaPOSError(
            "El resultado contiene un estado "
            "de aprobacion no permitido"
        )

    # 5. Validar monto recibido.
    monto_recibido = resultado_consulta.get("amount")

    if (
        type(monto_recibido) is not int
        or monto_recibido <= 0
    ):
        raise ValidacionDatosVentaPOSError(
            "El monto recibido no es valido"
        )

    if monto_recibido != monto_esperado:
        raise ValidacionDatosVentaPOSError(
            "El monto POS no coincide "
            "con el monto esperado"
        )

    # 6. Validar ticket recibido.
    ticket_recibido = resultado_consulta.get("ticket")

    if (
        not isinstance(ticket_recibido, str)
        or not ticket_recibido
        or ticket_recibido != ticket_recibido.strip()
        or len(ticket_recibido) > 24
    ):
        raise ValidacionDatosVentaPOSError(
            "El ticket recibido no es valido"
        )

    if ticket_recibido != ticket_esperado:
        raise ValidacionDatosVentaPOSError(
            "El ticket POS no coincide "
            "con el ticket esperado"
        )

    # 7. Resultado preliminar.
    return {
        "identidad_validada": True,
        "monto_validado": True,
        "ticket_validado": True,
        "idPosTxs": resultado_consulta.get("idPosTxs"),
        "amount": monto_recibido,
        "ticket": ticket_recibido,
        "responseCode": resultado_consulta.get("responseCode"),
        "requiere_validacion_final": True,
        "pago_aprobado": False,
        "puede_marcar_venta_pagada": False,
    }
