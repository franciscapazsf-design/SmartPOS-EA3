"""Contratos del Manual de Integración C2C 1.16, capítulo 10 (solo UAT)."""

import re
from dataclasses import asdict, dataclass


class Regla(Exception):
    """Mensaje local, controlado y apto para la interfaz."""


def exigir(condicion, mensaje):
    if not condicion:
        raise Regla(mensaje)


@dataclass(frozen=True)
class Operacion:
    nombre: str
    ruta: str
    pagina: int
    numero: int | None = None
    campos: tuple = ()
    efecto: bool = False

    def ficha(self, clave):
        datos = asdict(self)
        datos.update(clave=clave, metodo="POST" if self.numero or clave == "auth" else "GET")
        return datos


OPS = {
    "version": Operacion("Versión de API", "/api/version", 13),
    "auth": Operacion("Autenticación", "/api/postxs/auth", 14),
    "todos": Operacion("Listar terminales", "/api/posdata", 15),
    "sucursal": Operacion("POS por sucursal", "/api/posdata", 16, None, ("idsucursal",)),
    "poll": Operacion("Conexión", "/api/postxs/poll", 17, 106),
    "sale": Operacion(
        "Venta",
        "/api/postxs/sale",
        20,
        100,
        (
            "intento",
            "amount",
            "printOnPos",
            "saleType",
            "employeeId",
            "paymentCategory",
            "authBio",
            "authType",
            "rutToValidate",
            "amountWithValidation",
        ),
        True,
    ),
    "refund": Operacion(
        "Anulación", "/api/postxs/refund", 28, 102, ("operationId", "printOnPos"), True
    ),
    "close": Operacion("Cierre de terminal", "/api/postxs/close", 32, 103, ("printOnPos",), True),
    "details": Operacion("Detalle de ventas", "/api/postxs/details", 37, 105, ("printOnPos",)),
    "return": Operacion(
        "Devolución",
        "/api/postxs/return",
        41,
        108,
        ("authorizationCode", "amount", "printOnPos"),
        True,
    ),
    "duplicate": Operacion(
        "Duplicado de comprobante",
        "/api/postxs/duplicate",
        45,
        109,
        ("operationId", "printOnPos"),
    ),
    "bioauth": Operacion(
        "Validación de identidad",
        "/api/postxs/bioauth",
        50,
        121,
        ("authType", "rutToValidate"),
        True,
    ),
    # El ejemplo de solicitud y ambas respuestas identifican 129 (pp. 53 y 55).
    "c2cmode": Operacion("Modo C2C", "/api/postxs/c2cmode", 53, 129, ("c2cMode",), True),
    "printservice": Operacion("Impresión", "/api/postxs/printservice", 56, 117, ("details",), True),
    "cloud": Operacion("Consulta Cloud", "/api/postxs/{idPosTxs}", 63, None, ("idPosTxs",)),
    "get_transaction": Operacion(
        "Consulta al POS", "/api/postxs/get_transaction", 65, 99, ("idPosTxs",)
    ),
}
CONSULTAS = ("cloud", "get_transaction")
FINANCIERAS = ("sale", "refund", "return")
METODOS = {
    1: "Getnet",
    2: "Santander QR",
    3: "ConCarnet",
    4: "Pluxee",
    5: "Edenred",
    6: "Amipass",
    7: "QR EMV",
    8: "QR Millas",
    9: "Otro 2",
    10: "Otro 3",
    11: "Otro 4",
}


def entero(valor, nombre, minimo=1, maximo=9223372036854775807):
    exigir(
        type(valor) is int and minimo <= valor <= maximo,
        f"Revisa {nombre}. Se requiere un entero entre {minimo} y {maximo}.",
    )
    return valor


def cadena(valor, nombre, maximo):
    exigir(
        isinstance(valor, str)
        and 0 < len(valor) <= maximo
        and valor.strip() == valor
        and valor.isprintable(),
        f"Revisa {nombre} (máximo {maximo} caracteres).",
    )
    return valor


def booleano(valor, nombre):
    exigir(type(valor) is bool, f"{nombre} debe ser verdadero o falso.")
    return valor


def keypos(terminal, sucursal, serie):
    # Las tablas indican 8 posiciones. Los ejemplos también traen 9.
    tid = cadena(terminal, "terminal", 9)
    exigir(re.fullmatch("[a-zA-Z0-9]+", tid), "El identificador del terminal no es válido.")
    return {
        "idTerminal": tid,
        "idSucursal": entero(sucursal, "sucursal", 1, 999999),
        "serialNumber": cadena(serie, "serie del POS", 12),
    }


def validar_impresion(lineas):
    exigir(type(lineas) is list and 1 <= len(lineas) <= 200, "Indica entre 1 y 200 líneas.")
    secuencias = set()
    for linea in lineas:
        exigir(
            type(linea) is dict and set(linea) == {"printSeq", "type", "encode", "data", "align"},
            "Cada línea debe tener printSeq, type, encode, data y align.",
        )
        n = entero(linea["printSeq"], "secuencia")
        exigir(n not in secuencias, "Cada printSeq debe ser único.")
        secuencias.add(n)
        exigir(linea["align"] in ("left", "center", "right"), "Alineación incorrecta.")
        tipo, cod, detalle = linea["type"], linea["encode"], linea["data"]
        if tipo == "array":
            exigir(
                cod == "" and type(detalle) is list and 1 <= len(detalle) <= 100,
                "array requiere una lista de ítems y encode vacío.",
            )
            for item in detalle:
                exigir(
                    type(item) is dict and len(item) == 1,
                    "Se espera un objeto por ítem.",
                )
                k, v = next(iter(item.items()))
                exigir(re.fullmatch("item[0-9]+", k), "Usa claves item0, item1, …")
                cadena(v, "texto del ítem", 48)
        elif tipo == "text":
            exigir(cod == "", "El texto requiere encode vacío.")
            cadena(detalle, "texto de impresión", 48)
        elif tipo == "barcode":
            exigir(
                cod == "ean13" and type(detalle) is str and re.fullmatch("[0-9]{13}", detalle),
                "El código EAN13 requiere 13 dígitos.",
            )
        else:
            exigir(
                tipo == "printcode" and cod in ("qr", "pdf417"),
                "Usa printcode con qr o pdf417.",
            )
            cadena(detalle, "datos del código", 2048)
    return sorted(lineas, key=lambda x: x["printSeq"])


def parametros(clave, valores):
    exigir(clave in OPS, "Operación desconocida.")
    exigir(
        type(valores) is dict and not set(valores).difference(OPS[clave].campos),
        "Hay campos ajenos a la operación.",
    )
    v = dict(valores)
    if "printOnPos" in OPS[clave].campos:
        v["printOnPos"] = booleano(v.get("printOnPos", False), "Imprimir en POS")
    if clave == "sucursal":
        entero(v.get("idsucursal"), "sucursal", 1, 999999)
    if clave in CONSULTAS:
        identificador = v.get("idPosTxs")
        if type(identificador) is str and re.fullmatch("[1-9][0-9]{0,18}", identificador):
            v["idPosTxs"] = int(identificador)
        entero(v.get("idPosTxs"), "idPosTxs")
    if clave in ("refund", "duplicate"):
        entero(v.get("operationId"), "operationId", 0 if clave == "duplicate" else 1)
    if clave in ("sale", "return"):
        entero(v.get("amount"), "monto en CLP")
    if clave == "return":
        cadena(v.get("authorizationCode"), "código de autorización", 20)
    if clave == "sale":
        entero(v.get("intento"), "intento")
        v["employeeId"] = entero(v.get("employeeId", 1), "vendedor", 0, 9999)
        v["saleType"] = entero(v.get("saleType", 0), "tipo de venta", 0, 6)
        if "paymentCategory" in v:
            exigir(
                v["paymentCategory"] == "FOOD_BENEFIT",
                "La categoría de pago no es válida.",
            )
        if not booleano(v.get("authBio", False), "Biometría"):
            exigir(
                not set(v).intersection(("authType", "amountWithValidation", "rutToValidate")),
                "Activa la validación de identidad para enviar sus campos.",
            )
        if "amountWithValidation" in v:
            entero(v["amountWithValidation"], "monto con validación", 1, v["amount"])
    if clave == "bioauth" or v.get("authBio"):
        entero(v.get("authType"), "tipo de validación", 0, 1)
        if "rutToValidate" in v:
            rut = cadena(v["rutToValidate"], "RUT de prueba", 10)
            exigir(
                re.fullmatch("[0-9]{1,8}-[0-9Kk]", rut),
                "Usa RUT de prueba sin puntos, con guion.",
            )
    if clave == "c2cmode":
        booleano(v.get("c2cMode"), "Modo desatendido")
    if clave == "printservice":
        v["details"] = validar_impresion(v.get("details"))
    return v


def solicitud(clave, v, pos, correlacion, ticket=None, webhook=None):
    """Devuelve (ruta, query, JSON). Las credenciales nunca vienen del formulario."""
    op = OPS[clave]
    if op.numero is None:
        exigir(not webhook, "El webhook solo se envía en comandos con cuerpo JSON.")
        ruta = op.ruta.format(**v)
        return ruta, v if clave == "sucursal" else None, None
    body = {
        **pos,
        "command": op.numero,
        "customId": cadena(correlacion, "customId", 25),
        **v,
    }
    if clave == "sale":
        body.pop("intento")
        body.update(
            ticketNumber=cadena(ticket, "ticket", 24),
            softwareName="SmartPOS",
            softwareVersion="2.0",
        )
    if webhook:
        body["webhook"] = webhook
    return op.ruta, None, body
