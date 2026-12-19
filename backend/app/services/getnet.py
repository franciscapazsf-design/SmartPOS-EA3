
import os

import httpx
from dotenv import load_dotenv

load_dotenv()


class GetnetError(Exception):
    pass


class GetnetResultadoIncierto(GetnetError):
    """
    La solicitud pudo llegar a Getnet,
    pero no tenemos una respuesta concluyente.
    No se debe reintentar automáticamente.
    """
    pass


def obtener_base_url():
    base_url = os.getenv(
        "GETNET_BASE_URL", ""
    ).rstrip("/")

    if not base_url:
        raise GetnetError(
            "Falta configurar GETNET_BASE_URL"
        )

    return base_url


# --------------------------------------------------
# 1. AUTENTICACIÓN
# --------------------------------------------------

def autenticar_getnet(
    *,
    client_id=None,
    client_secret=None,
    base_url=None,
):
    if base_url is None:
        base_url = obtener_base_url()

    if client_id is None and client_secret is None:
        client_id = os.getenv("GETNET_CLIENT_ID")
        client_secret = os.getenv("GETNET_CLIENT_SECRET")

    if not client_id or not client_secret:
        raise GetnetError(
            "Falta configurar las credenciales Getnet UAT"
        )

    try:
        respuesta = httpx.post(
            f"{base_url}/api/postxs/auth",
            data={
                "clientId": client_id,
                "clientSecret": client_secret
            },
            timeout=30.0
        )

        respuesta.raise_for_status()
        resultado = respuesta.json()

    except (httpx.HTTPError, ValueError) as error:
        raise GetnetError(
            "No fue posible comunicarse con Getnet UAT"
        ) from error

    if (
        resultado.get("code") != 1
        or resultado.get("status") != "OK"
    ):
        raise GetnetError(
            "Getnet rechazó la autenticación"
        )

    datos = resultado.get("data") or {}
    token = datos.get("token")

    if not token:
        raise GetnetError(
            "Getnet no devolvió un token válido"
        )

    return {
        "autenticado": True,
        "expires_in": datos.get("expires_in"),
        "token": token
    }


# --------------------------------------------------
# 2. LISTAR TERMINALES
# --------------------------------------------------

def listar_terminales_getnet():
    token = autenticar_getnet()["token"]
    base_url = obtener_base_url()

    try:
        respuesta = httpx.get(
            f"{base_url}/api/posdata",
            headers={
                "Authorization": f"Bearer {token}"
            },
            timeout=30.0
        )

        respuesta.raise_for_status()
        resultado = respuesta.json()

    except (httpx.HTTPError, ValueError) as error:
        raise GetnetError(
            "No fue posible consultar los terminales UAT"
        ) from error

    if (
        resultado.get("code") != 1
        or resultado.get("status") != "OK"
    ):
        raise GetnetError(
            "Getnet no pudo entregar los terminales"
        )

    terminales = resultado.get("data")

    if not isinstance(terminales, list):
        raise GetnetError(
            "Formato de terminales inesperado"
        )

    return terminales


# --------------------------------------------------
# 3. VERIFICAR CONEXIÓN POS
# --------------------------------------------------

def verificar_conexion_pos(
    *,
    client_id=None,
    client_secret=None,
    id_terminal=None,
    id_sucursal=None,
    serial_number=None,
    base_url=None,
):
    if base_url is None:
        base_url = obtener_base_url()

    if all(
        valor is None
        for valor in (
            id_terminal,
            id_sucursal,
            serial_number,
        )
    ):
        id_terminal = os.getenv("GETNET_ID_TERMINAL")
        id_sucursal = os.getenv("GETNET_ID_SUCURSAL")
        serial_number = os.getenv("GETNET_SERIAL_NUMBER")

    token = autenticar_getnet(
        client_id=client_id,
        client_secret=client_secret,
        base_url=base_url,
    )["token"]

    if not all([
        id_terminal,
        id_sucursal,
        serial_number
    ]):
        raise GetnetError(
            "Faltan datos del terminal Getnet en .env"
        )

    try:
        respuesta = httpx.post(
            f"{base_url}/api/postxs/poll",
            headers={
                "Authorization": f"Bearer {token}"
            },
            json={
                "idTerminal": id_terminal,
                "idSucursal": int(id_sucursal),
                "serialNumber": serial_number,
                "command": 106
            },
            timeout=310.0
        )

        respuesta.raise_for_status()
        resultado = respuesta.json()

    except httpx.TimeoutException as error:
        raise GetnetError(
            "TIMEOUT: Getnet no respondió. "
            "El resultado del POLL es desconocido."
        ) from error

    except httpx.HTTPStatusError as error:
        codigo = error.response.status_code

        try:
            detalle = error.response.json()

            mensaje = {
                "code": detalle.get("code"),
                "status": detalle.get("status"),
                "message": detalle.get("message")
            }

        except (ValueError, AttributeError):
            mensaje = "Sin detalle JSON disponible"

        raise GetnetError(
            f"Getnet respondió con HTTP {codigo}. "
            f"Detalle: {mensaje}"
        ) from error

    except httpx.RequestError as error:
        raise GetnetError(
            f"Error de comunicación: "
            f"{type(error).__name__}"
        ) from error

    except ValueError as error:
        raise GetnetError(
            "Getnet devolvió una respuesta JSON inválida"
        ) from error

    if (
        resultado.get("code") != 1
        or resultado.get("status") != "OK"
    ):
        raise GetnetError(
            "Getnet no pudo completar la verificación"
        )

    datos = resultado.get("data") or {}
    respuesta_pos = datos.get("response") or {}

    return {
        "id_pos_txs": datos.get("idPosTxs"),
        "response_code": respuesta_pos.get(
            "responseCode"
        ),
        "response_message": respuesta_pos.get(
            "responseMessage"
        ),
        "connected": respuesta_pos.get("connected")
    }


# --------------------------------------------------
# 4. CONSULTAR TRANSACCIÓN
# --------------------------------------------------

def consultar_transaccion_getnet(id_pos_txs: str):
    """
    Consulta una operación C2C.
    No realiza cobros.
    """

    if (
        not id_pos_txs
        or not str(id_pos_txs).isdigit()
    ):
        raise GetnetError(
            "El identificador de transacción no es válido"
        )

    token = autenticar_getnet()["token"]
    base_url = obtener_base_url()

    try:
        respuesta = httpx.get(
            f"{base_url}/api/postxs/{id_pos_txs}",
            headers={
                "Authorization": f"Bearer {token}"
            },
            timeout=30.0
        )

        respuesta.raise_for_status()
        resultado = respuesta.json()

    except httpx.TimeoutException as error:
        raise GetnetError(
            "Timeout consultando la transacción"
        ) from error

    except httpx.HTTPStatusError as error:
        raise GetnetError(
            "Consulta rechazada: HTTP "
            f"{error.response.status_code}"
        ) from error

    except httpx.RequestError as error:
        raise GetnetError(
            "Error de conexión: "
            f"{type(error).__name__}"
        ) from error

    except ValueError as error:
        raise GetnetError(
            "Respuesta JSON inválida"
        ) from error

    return resultado


# --------------------------------------------------
# 5. ENVIAR VENTA C2C
# --------------------------------------------------

def enviar_venta_getnet(solicitud: dict):
    """
    Envía una solicitud SALE a Getnet C2C.

    IMPORTANTE:
    - Esta función SÍ puede iniciar un cobro.
    - No debe ejecutarse sin reservar previamente
      el intento de pago en PostgreSQL.
    - Un timeout NO significa que el pago falló.
    - No realiza reintentos automáticos.
    - La aceptación de la solicitud NO confirma
      la aprobación del pago.
    """

    if not isinstance(solicitud, dict):
        raise GetnetError(
            "La solicitud de venta debe ser un diccionario"
        )

    if solicitud.get("command") != 100:
        raise GetnetError(
            "El comando de venta debe ser 100"
        )

    monto = solicitud.get("amount")

    if (
        not isinstance(monto, int)
        or isinstance(monto, bool)
        or monto <= 0
    ):
        raise GetnetError(
            "El monto de venta debe ser un entero positivo"
        )

    campos_obligatorios = [
        "idTerminal",
        "idSucursal",
        "serialNumber",
        "ticketNumber",
        "customId"
    ]

    for campo in campos_obligatorios:
        if not solicitud.get(campo):
            raise GetnetError(
                f"Falta el campo obligatorio: {campo}"
            )

    # La autenticación se realiza antes del SALE.
    token = autenticar_getnet()["token"]
    base_url = obtener_base_url()

    try:
        respuesta = httpx.post(
            f"{base_url}/api/postxs/sale",
            headers={
                "Authorization": f"Bearer {token}"
            },
            json=solicitud,
            timeout=310.0
        )

    except httpx.TimeoutException as error:
        raise GetnetResultadoIncierto(
            "Timeout durante el envío SALE. "
            "El cobro podría haberse iniciado. "
            "No reenviar automáticamente."
        ) from error

    except httpx.RequestError as error:
        raise GetnetResultadoIncierto(
            "Error de comunicación durante SALE: "
            f"{type(error).__name__}. "
            "No reenviar automáticamente."
        ) from error

    # Desde este punto hubo una respuesta HTTP,
    # pero todavía no sabemos si fue aceptada
    # ni cuál es el resultado del pago.
    if respuesta.status_code >= 400:
        raise GetnetResultadoIncierto(
            "Getnet respondió HTTP "
            f"{respuesta.status_code} al SALE. "
            "Requiere revisión antes de reintentar."
        )

    try:
        resultado = respuesta.json()

    except ValueError as error:
        raise GetnetResultadoIncierto(
            "Getnet respondió al SALE con JSON inválido. "
            "No reenviar automáticamente."
        ) from error

    if not isinstance(resultado, dict):
        raise GetnetResultadoIncierto(
            "Formato de respuesta SALE inesperado"
        )

    if (
        resultado.get("code") != 1
        or resultado.get("status") != "OK"
    ):
        raise GetnetResultadoIncierto(
            "Getnet no confirmó la aceptación del SALE. "
            "Revisar la operación antes de reintentar."
        )

    datos = resultado.get("data") or {}

    if not isinstance(datos, dict):
        raise GetnetResultadoIncierto(
            "Datos de respuesta SALE inesperados"
        )

    id_pos_txs = datos.get("idPosTxs")

    if not id_pos_txs:
        raise GetnetResultadoIncierto(
            "Getnet aceptó el SALE, pero no devolvió "
            "idPosTxs. Requiere conciliación."
        )

    return {
        "solicitud_aceptada": True,
        "pago_aprobado": False,
        "resultado_pago": "PENDIENTE",
        "id_pos_txs": str(id_pos_txs),
        "codigo_api": resultado.get("code"),
        "estado_api": resultado.get("status"),
        "mensaje_api": resultado.get("message")
    }
