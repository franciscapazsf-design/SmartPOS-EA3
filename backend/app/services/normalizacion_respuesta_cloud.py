"""Normalización de respuestas Getnet Cloud C2C; no cobra ni escribe en BD."""
from typing import Any

class NormalizacionRespuestaCloudError(Exception):
    pass
CODIGOS_TECNICOS_INCIERTOS = {1001, 1002, 1003, 1004, 1005, 2001, 2002, 2003}

def _codigo_int(valor: Any):
    if isinstance(valor, bool) or valor is None:
        return None
    try:
        return int(str(valor).strip())
    except (TypeError, ValueError):
        return None

def normalizar_respuesta_cloud(respuesta: Any) -> dict:
    base = {
        "estado": "ERROR_CONSULTA", "pago_aprobado": False,
        "response_code": None, "response_message": None, "monto": None,
        "ticket": None, "authorization_code": None, "mensaje_cloud": None,
        "requiere_revision": True, "respuesta_original": respuesta,
    }
    if not isinstance(respuesta, dict):
        return {**base, "mensaje_cloud": "La respuesta Cloud no es un objeto JSON válido."}

    code = _codigo_int(respuesta.get("code"))
    status = str(respuesta.get("status") or "").upper()
    message = str(respuesta.get("message") or "")
    base["mensaje_cloud"] = message

    if code == 2 and status == "OK":
        return {**base, "estado": "EN_PROCESO", "requiere_revision": False}
    if code == 0 or status == "ERROR" or code != 1 or status != "OK":
        return base

    datos = respuesta.get("data")
    if not isinstance(datos, dict):
        return {**base, "mensaje_cloud": message or "Respuesta final sin objeto data."}

    # La sección 10.16 muestra campos directamente en data; se admite además response anidado.
    pos = datos.get("response") if isinstance(datos.get("response"), dict) else datos
    response_code = _codigo_int(pos.get("responseCode"))
    response_message = pos.get("responseMessage")
    resultado = {
        **base, "response_code": response_code, "response_message": response_message,
        "monto": pos.get("amount"), "ticket": pos.get("ticket"),
        "authorization_code": pos.get("authorizationCode"), "requiere_revision": False,
    }
    if response_code == 0:
        return {**resultado, "estado": "APROBADO", "pago_aprobado": True}
    if response_code == 1006:
        return {**resultado, "estado": "CANCELADO"}
    if response_code == 1007:
        return {**resultado, "estado": "NO_ENCONTRADA",
                "mensaje_cloud": response_message or "No existe transacción",
                "requiere_revision": True}
    if response_code in CODIGOS_TECNICOS_INCIERTOS:
        return {**resultado, "estado": "RESULTADO_INCIERTO", "requiere_revision": True}
    if response_code is None:
        return {**resultado, "estado": "RESULTADO_INCIERTO",
                "mensaje_cloud": "La respuesta final no contiene un responseCode válido.",
                "requiere_revision": True}
    return {**resultado, "estado": "RECHAZADO"}
