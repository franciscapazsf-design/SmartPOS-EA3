"""Interpretación conservadora. Nunca devolver el JSON crudo del proveedor."""

import re
import unicodedata

from .manual import CONSULTAS, METODOS, OPS, Regla, exigir, keypos


def campos(obj):
    exigir(type(obj) is dict, "Formato de respuesta no válido.")
    salida = {}
    for k, v in obj.items():
        nombre = k.strip().lower()
        if nombre in salida:
            exigir(
                type(v) is type(salida[nombre]) and salida[nombre] == v,
                "La respuesta contiene campos contradictorios.",
            )
        salida[nombre] = v
    return salida


def num(valor, positivo=False):
    if type(valor) is str and re.fullmatch(r"[0-9]{1,19}", valor):
        valor = int(valor)
    exigir(
        type(valor) is int and (1 if positivo else 0) <= valor <= 9223372036854775807,
        "Valor numérico inválido en la respuesta del terminal.",
    )
    return valor


# Proyección explícita del Response Object, no copia del cuerpo del proveedor.
# No conserva PAN, BIN, cuenta, vencimiento, tokens, RUT ni textos arbitrarios.
def detalle_tecnico(r, esperado, autorizacion=False):
    detalle = {}
    for nombre in (
        "FunctionCode", "ResponseCode", "Amount", "SharesNumber",
        "SharesAmount", "OperationId", "EmployeeId", "Tip", "SaleType",
        "PosMode", "Cashback", "PaymentMethod", "IntegrationType",
        "RutCheckResult",
    ):
        valor = r.get(nombre.lower())
        if valor is not None:
            try:
                num(valor)
            except Regla:
                continue
            detalle[nombre] = valor
    for nombre in ("Success", "Connected", "Active", "RutMatch"):
        valor = r.get(nombre.lower())
        if type(valor) is bool:
            detalle[nombre] = valor
    for nombre in ("CardType", "CardBrand"):
        valor = r.get(nombre.lower())
        if isinstance(valor, str) and re.fullmatch(r"[A-Za-z]{1,12}", valor):
            detalle[nombre] = valor
    for nombre in ("AccountingDate", "RealDate"):
        valor = r.get(nombre.lower())
        if isinstance(valor, str) and re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}[ T][0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})?", valor
        ):
            detalle[nombre] = valor
    valor = r.get("entrymode")
    if (type(valor) is int and 0 <= valor <= 999) or (
        isinstance(valor, str) and re.fullmatch(r"[0-9]{1,3}", valor)
    ):
        detalle["EntryMode"] = valor
    valor = r.get("responsemessage")
    if isinstance(valor, str):
        normalizado = "".join(c for c in unicodedata.normalize("NFD", valor.strip().casefold()) if not unicodedata.combining(c))
        if normalizado in {
            "aprobado", "aprobada", "rechazado", "rechazada", "cancelado", "cancelada",
            "error", "ok", "transaccion finalizada", "transaccion no encontrada",
            "operacion exitosa", "sin conexion", "timeout", "tiempo de espera agotado",
        }:
            detalle["ResponseMessage"] = valor.strip()
    ticket = r.get("ticket")
    if isinstance(ticket, str) and ticket == esperado.get("ticket", esperado.get("ticketNumber")):
        detalle["Ticket"] = ticket
    # Solo se conserva el código de autorización de una venta aprobada y
    # vinculada al ticket y monto esperados. No se guarda la clave solicitada
    # para devolución ni códigos de una consulta sin vínculo comprobado.
    codigo = r.get("authorizationcode")
    if autorizacion and isinstance(codigo, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,20}", codigo) and not re.search(r"[0-9]{9,}", codigo):
        detalle["AuthorizationCode"] = codigo
    return detalle


def resumen_venta(datos):
    r = campos(datos)
    salida = {}
    for k, etiqueta in [
        ("operationid", "operationId"),
        ("amount", "monto"),
        ("functioncode", "funcion"),
        ("responsecode", "codigoPOS"),
    ]:
        if k in r:
            salida[etiqueta] = num(r[k])
    if "paymentmethod" in r:
        codigo = num(r["paymentmethod"])
        salida["medio"] = METODOS.get(codigo, f"Sin identificar (código {codigo})")
    return salida


def recibo(datos):
    t = campos(datos).get("data")
    if not isinstance(t, dict):
        return None
    value = campos(t).get("idpostxs")
    return str(num(value, True)) if value is not None else None


def interpretar(clave, original, esperado, asincrono=False):
    env = campos(original)
    if clave == "version":
        ver = env.get("version")
        exigir(
            isinstance(ver, str) and re.fullmatch(r"[0-9]+(\.[0-9]+){1,5}", ver),
            "Versión de API no reconocida.",
        )
        return {"estado": "DISPONIBLE", "version": ver}
    code, data = env.get("code"), env.get("data")
    exigir(type(code) is int and code in (0, 1, 2), "Código de API no reconocido.")
    out = {"codigoAPI": code}

    def terminar(estado, **extras):
        if estado not in ("APROBADA_POS", "RECUPERADA_POS", "CONSULTA_VERIFICADA"):
            out.get("respuestaTecnica", {}).pop("AuthorizationCode", None)
        return {**out, "estado": estado, **extras}

    if clave in CONSULTAS:
        out["idConsultado"] = str(esperado["idPosTxs"])
    if code == 0:
        return terminar("INCIERTO" if OPS[clave].numero else "ERROR_API")
    exigir(env.get("status") == "OK", "Estado de API contradictorio.")
    if code == 2:
        referencia = recibo(original)
        if referencia:
            out["idPosTxs"] = referencia
            if clave == "get_transaction" and referencia != out["idConsultado"]:
                out["idSolicitudConsulta"] = referencia
        return terminar("EN_PROCESO")
    if clave in ("todos", "sucursal"):
        exigir(isinstance(data, list), "La API no devolvió una lista de terminales.")
        terminales = []
        for item in data:
            d = campos(item)
            tid = d.get("idterminal")
            exigir(type(tid) in (int, str), "Falta el identificador del terminal.")
            pos = keypos(str(tid), d.get("idsucursal"), d.get("serialnumber"))
            if clave == "sucursal":
                exigir(
                    pos["idSucursal"] == esperado["idsucursal"],
                    "Getnet devolvió otra sucursal.",
                )
            if pos not in terminales:
                terminales.append(pos)
        return terminar("LISTADO", total=len(terminales), _terminales=terminales)
    t = campos(data)
    referencia = recibo(original)
    if referencia:
        out["idPosTxs"] = referencia
        if clave == "get_transaction" and referencia != out["idConsultado"]:
            out["idSolicitudConsulta"] = referencia
    if "customid" in t and clave not in CONSULTAS:
        exigir(
            t["customid"] == esperado.get("customId"),
            "Referencia de solicitud inconsistente.",
        )
    if "response" in t and t["response"] is not None:
        r = campos(t["response"])
        for k in ("functioncode", "responsecode", "amount", "ticket", "operationid"):
            if k in t:
                exigir(
                    k in r and r[k] == t[k] and type(r[k]) is type(t[k]),
                    "La respuesta plana contradice el detalle.",
                )
    elif "functioncode" in t:
        r = t
    else:
        exigir(referencia is not None, "Falta el ID o el resultado del terminal.")
        return terminar("ENVIADA" if asincrono else "EN_PROCESO")
    fun, rc = num(r.get("functioncode"), True), num(r.get("responsecode"))
    out.update(funcion=fun, codigoPOS=rc)
    out["respuestaTecnica"] = detalle_tecnico(r, esperado)
    if clave in CONSULTAS:
        if rc == 1007:
            return terminar("NO_ENCONTRADA")
        exigir(
            fun in {o.numero for o in OPS.values() if o.numero},
            "Función consultada desconocida.",
        )
        # Cloud consulta la transacción original. El comando 99 es un POST:
        # su envoltorio puede tener un ID nuevo para la propia consulta al POS.
        # La vinculación de la operación original se comprueba por sus datos.
        if clave == "cloud" and referencia and referencia != out["idConsultado"]:
            return terminar("INCONSISTENTE")
        if clave == "get_transaction" and r is not t:
            if (
                "customid" in t and esperado.get("customId") is not None
                and t["customid"] != esperado["customId"]
            ):
                return terminar("INCONSISTENTE")
            if "idpostxs" in r:
                try:
                    if str(num(r["idpostxs"], True)) != out["idConsultado"]:
                        return terminar("INCONSISTENTE")
                except Regla:
                    return terminar("INCONSISTENTE")
        if esperado.get("soloConsulta"):
            if fun != esperado["funcionOriginal"] or (
                esperado.get("codigoOriginal") is not None and rc != esperado["codigoOriginal"]
            ):
                return terminar("INCONSISTENTE")
            if esperado.get("operacionOriginal") is not None:
                try:
                    if num(r.get("operationid")) != esperado["operacionOriginal"]:
                        return terminar("INCONSISTENTE")
                except Regla:
                    return terminar("INCONSISTENTE")
        if "funcionEsperada" in esperado:
            if fun != esperado["funcionEsperada"] or (
                esperado.get("operacionEsperada")
                and esperado["operacionEsperada"] != r.get("operationid")
            ):
                return terminar("INCONSISTENTE")
            if rc == 0 and r.get("success") is not True:
                return terminar("INCIERTO")
            out["referenciaValidada"] = True
        if "ticket" in esperado:
            if (
                fun != 100
                or r.get("ticket") != esperado["ticket"]
                or type(r.get("amount")) is not int
                or r["amount"] not in esperado["montos"]
            ):
                return terminar("INCONSISTENTE")
            out["referenciaValidada"] = True
    else:
        exigir(
            fun == OPS[clave].numero,
            "La función recibida no corresponde al comando enviado.",
        )
    if rc in (96, 2001, 2002):
        return terminar("INCIERTO")
    if clave == "duplicate" and rc == 1007:
        return terminar("NO_ENCONTRADA")
    if clave == "poll":
        conectado = r.get("connected")
        if conectado is True and rc == 0:
            return terminar("CONECTADO")
        return terminar("NO_CONECTADO" if conectado is False else "INCIERTO")
    if clave == "sale":
        if not referencia:
            return terminar("INCIERTO")
        if (
            r.get("ticket") != esperado["ticketNumber"]
            or type(r.get("amount")) is not int
            or r["amount"] not in esperado["montos"]
        ):
            return terminar("INCONSISTENTE")
    out["respuestaTecnica"] = detalle_tecnico(
        r, esperado,
        autorizacion=fun == 100 and rc == 0 and (
            clave == "sale" or (clave in CONSULTAS and out.get("referenciaValidada") is True)
        ),
    )
    if rc == 0 and esperado.get("descuento") == r.get("amount") and "descuento" in esperado:
        if r.get("rutmatch") is not True or r.get("rutcheckresult") not in (
            (2,) if esperado.get("authType") else (1, 2)
        ):
            return terminar("INCONSISTENTE")
    if rc != 0:
        if r.get("success") is True:
            return terminar("INCONSISTENTE")
        if esperado.get("soloConsulta"):
            return terminar("CONSULTA_VERIFICADA")
        return terminar("CANCELADA_POS" if rc in (1006, 2003) else "RECHAZADA_POS")
    if r.get("success", True) is not True:
        return terminar("INCONSISTENTE")
    if clave in CONSULTAS:
        out.update(resumen_venta(r))
        if fun == 100:
            if not out.get("monto") or not out.get("operationId") or not r.get("ticket"):
                return terminar("INCIERTO")
        if esperado.get("soloConsulta"):
            return terminar("CONSULTA_VERIFICADA")
        return terminar("RECUPERADA_POS" if out.get("referenciaValidada") else "CONSULTADA")
    if clave in ("refund", "return", "close") and r.get("success") is not True:
        return terminar("INCIERTO")
    if clave in ("refund", "return", "duplicate", "sale"):
        out.update(resumen_venta(r))
        if not out.get("operationId"):
            return terminar("INCIERTO")
        if clave in ("refund", "duplicate") and esperado["operationId"] not in (
            0,
            out["operationId"],
        ):
            return terminar("INCONSISTENTE")
        if clave == "sale":
            if not r.get("ticket") or not out.get("monto"):
                return terminar("INCIERTO")
            return terminar("APROBADA_POS")
    if clave in ("details", "close"):
        if "saledetails" in r:
            exigir(type(r["saledetails"]) is list, "Detalle de ventas no válido.")
            filas = [resumen_venta(i) for i in r["saledetails"]]
            out.update(ventas=filas, total=len(filas))
        elif not esperado.get("printOnPos"):
            return terminar("SIN_DETALLE")
    if clave == "bioauth":
        coincide, control = r.get("rutmatch"), num(r.get("rutcheckresult"))
        exigir(
            type(coincide) is bool and control in (0, 1, 2, 3),
            "Resultado de identidad incompleto.",
        )
        ok = coincide and control in ((2,) if esperado["authType"] else (1, 2))
        return terminar("VALIDADA" if ok else "SIN_VALIDAR", coincide=coincide, control=control)
    if clave == "c2cmode":
        if r.get("active") is not esperado["c2cMode"]:
            return terminar("INCONSISTENTE")
        out["desatendido"] = r["active"]
    return terminar(
        {
            "return": "DEVUELTA",
            "refund": "ANULADA",
            "close": "CERRADO",
            "details": "DETALLE",
            "printservice": "IMPRESA",
            "duplicate": "DUPLICADO",
            "c2cmode": "MODO_CONFIRMADO",
        }[clave]
    )
