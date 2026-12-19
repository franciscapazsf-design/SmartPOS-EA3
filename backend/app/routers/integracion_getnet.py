import os

from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services import getnet


router = APIRouter(
    prefix="/integracion-getnet",
    tags=["RF01 - Configuracion Getnet UAT"],
)


class ConfiguracionRespuesta(BaseModel):

    ambiente_objetivo: str
    url_configurada: bool
    url_uat_autorizada: bool
    credenciales_configuradas: bool
    terminal_configurado: bool
    listo_para_autenticar: bool


class AutenticacionRespuesta(BaseModel):

    ambiente: str
    autenticado: bool
    mensaje: str


def validar_url_https(valor: str) -> bool:

    if not valor or any(c.isspace() for c in valor):
        return False

    try:

        url = urlsplit(valor)

        # Validar tambien el formato del puerto.
        puerto = url.port

        return bool(
            url.scheme == "https"
            and url.hostname
            and url.username is None
            and url.password is None
            and not url.query
            and not url.fragment
        )

    except ValueError:
        return False


def revisar_configuracion():

    base_url = os.getenv(
        "GETNET_BASE_URL", ""
    ).rstrip("/")

    url_autorizada = os.getenv(
        "GETNET_UAT_BASE_URL_AUTORIZADA", ""
    ).rstrip("/")

    ambiente_valido = (
        validar_url_https(base_url)
        and validar_url_https(url_autorizada)
        and base_url == url_autorizada
    )

    credenciales = all(
        bool(os.getenv(variable, "").strip())
        for variable in (
            "GETNET_CLIENT_ID",
            "GETNET_CLIENT_SECRET",
        )
    )

    terminal = all(
        bool(os.getenv(variable, "").strip())
        for variable in (
            "GETNET_ID_TERMINAL",
            "GETNET_ID_SUCURSAL",
            "GETNET_SERIAL_NUMBER",
        )
    )

    return ConfiguracionRespuesta(
        ambiente_objetivo="UAT",
        url_configurada=bool(base_url),
        url_uat_autorizada=ambiente_valido,
        credenciales_configuradas=credenciales,
        terminal_configurado=terminal,
        listo_para_autenticar=(
            ambiente_valido and credenciales
        ),
    )


@router.get(
    "/configuracion",
    response_model=ConfiguracionRespuesta,
)
def obtener_configuracion():

    return revisar_configuracion()


@router.post(
    "/autenticacion/verificar",
    response_model=AutenticacionRespuesta,
)
def verificar_autenticacion():

    configuracion = revisar_configuracion()

    if not configuracion.url_uat_autorizada:

        raise HTTPException(
            status_code=409,
            detail=(
                "La URL no corresponde al ambiente "
                "UAT autorizado."
            ),
        )

    if not configuracion.credenciales_configuradas:

        raise HTTPException(
            status_code=409,
            detail="Credenciales UAT no configuradas.",
        )

    try:

        resultado = getnet.autenticar_getnet()

    except (
        getnet.GetnetError,
        ValueError,
        TypeError,
        AttributeError,
    ):

        raise HTTPException(
            status_code=502,
            detail=(
                "No fue posible verificar "
                "la autenticacion Getnet UAT."
            ),
        ) from None

    if (
        not isinstance(resultado, dict)
        or resultado.get("autenticado") is not True
        or not isinstance(resultado.get("token"), str)
        or not resultado["token"].strip()
    ):

        raise HTTPException(
            status_code=502,
            detail="Respuesta de autenticacion no valida.",
        )

    return AutenticacionRespuesta(
        ambiente="UAT",
        autenticado=True,
        mensaje="Autenticacion Getnet UAT exitosa.",
    )
