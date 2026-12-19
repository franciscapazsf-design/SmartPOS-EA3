
import os

import httpx

from app.services.getnet import (
    autenticar_getnet,
    obtener_base_url,
    GetnetError,
)


class ConsultaTransaccionPOSError(GetnetError):
    pass


def consultar_transaccion_pos(id_pos_txs: str):
    """
    Consulta una transaccion almacenada en el POS
    mediante GET_TRANSACTION (comando 99).

    No ejecuta SALE.
    No modifica PostgreSQL.
    No aprueba pagos automaticamente.
    """

    # 1. Validar identificador Getnet.
    id_valido = (
        isinstance(id_pos_txs, str)
        and 0 < len(id_pos_txs) <= 150
        and id_pos_txs.isascii()
        and id_pos_txs.isdecimal()
        and int(id_pos_txs) > 0
    )

    if not id_valido:
        raise ConsultaTransaccionPOSError(
            "El idPosTxs debe ser un entero positivo "
            "representado mediante digitos ASCII"
        )

    # 2. Recuperar configuracion del POS.
    id_terminal = os.getenv("GETNET_ID_TERMINAL")
    id_sucursal = os.getenv("GETNET_ID_SUCURSAL")
    serial_number = os.getenv("GETNET_SERIAL_NUMBER")

    if not all([
        id_terminal,
        id_sucursal,
        serial_number,
    ]):
        raise ConsultaTransaccionPOSError(
            "Faltan datos del POS en el archivo .env"
        )

    try:
        sucursal = int(id_sucursal)
    except ValueError as error:
        raise ConsultaTransaccionPOSError(
            "GETNET_ID_SUCURSAL no es valido"
        ) from error

    # 3. Autenticar y obtener URL.
    token = autenticar_getnet()["token"]
    base_url = obtener_base_url()

    # 4. Preparar comando GET_TRANSACTION.
    solicitud = {
        "idTerminal": id_terminal,
        "idSucursal": sucursal,
        "serialNumber": serial_number,
        "command": 99,
        "idPosTxs": int(id_pos_txs),
    }

    # 5. Consultar Getnet.
    try:
        respuesta = httpx.post(
            f"{base_url}/api/postxs/get_transaction",
            headers={
                "Authorization": f"Bearer {token}"
            },
            json=solicitud,
            timeout=310.0,
        )

        respuesta.raise_for_status()
        resultado = respuesta.json()

    except httpx.TimeoutException as error:
        raise ConsultaTransaccionPOSError(
            "Timeout consultando el POS. "
            "El resultado sigue siendo desconocido."
        ) from error

    except httpx.HTTPStatusError as error:
        raise ConsultaTransaccionPOSError(
            "Getnet rechazo la consulta: HTTP "
            f"{error.response.status_code}"
        ) from error

    except httpx.RequestError as error:
        raise ConsultaTransaccionPOSError(
            "Error de comunicacion consultando el POS: "
            f"{type(error).__name__}"
        ) from error

    except ValueError as error:
        raise ConsultaTransaccionPOSError(
            "Getnet devolvio un JSON invalido"
        ) from error

    # 6. Validar respuesta general.
    if not isinstance(resultado, dict):
        raise ConsultaTransaccionPOSError(
            "Formato de respuesta inesperado"
        )

    if (
        resultado.get("code") != 1
        or resultado.get("status") != "OK"
    ):
        raise ConsultaTransaccionPOSError(
            "Getnet no pudo completar la consulta"
        )

    # 7. Conservar respuesta original.
    # No se interpreta como pago aprobado.
    return resultado
