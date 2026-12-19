import os

from dataclasses import dataclass
from secrets import token_urlsafe
from threading import Lock
from time import monotonic

from fastapi import APIRouter, HTTPException
from fastapi import Request, Response

from pydantic import BaseModel, ConfigDict
from pydantic import Field, SecretStr, StrictBool

from app.routers.integracion_getnet import (
    revisar_configuracion,
)


router = APIRouter(
    prefix="/integracion-getnet",
    tags=["RF01 - Perfil de configuracion"],
)

COOKIE = "smartpos_perfil"
DURACION = 1800

ORIGENES = {
    f"http://{host}:{puerto}"
    for host in ("localhost", "127.0.0.1")
    for puerto in (5173, 5174, 5175)
}


@dataclass(frozen=True, repr=False)
class PerfilGetnet:

    client_id: str
    client_secret: str
    id_terminal: str
    id_sucursal: str
    serial_number: str


perfiles = {}
bloqueo = Lock()


class PerfilCrear(BaseModel):

    model_config = ConfigDict(extra="forbid")

    id_terminal: str = Field(
        min_length=1,
        max_length=150,
    )

    id_sucursal: str = Field(
        pattern=r"^[0-9]+$",
        max_length=20,
    )

    serial_number: str = Field(
        min_length=1,
        max_length=150,
    )

    perfil_activo_esperado: StrictBool | None = None

    conservar_credenciales: StrictBool

    client_id: str | None = Field(
        default=None,
        max_length=512,
    )

    client_secret: SecretStr | None = Field(
        default=None,
        max_length=4096,
    )


class PerfilRespuesta(BaseModel):

    ambiente: str
    origen: str
    perfil_activo: bool

    id_terminal: str
    id_sucursal: str
    serial_number: str

    client_id_configurado: bool
    client_secret_configurado: bool

    url_uat_autorizada: bool


def perfil_inicial():

    return PerfilGetnet(
        client_id=os.getenv("GETNET_CLIENT_ID", ""),
        client_secret=os.getenv(
            "GETNET_CLIENT_SECRET", ""
        ),
        id_terminal=os.getenv(
            "GETNET_ID_TERMINAL", ""
        ),
        id_sucursal=os.getenv(
            "GETNET_ID_SUCURSAL", ""
        ),
        serial_number=os.getenv(
            "GETNET_SERIAL_NUMBER", ""
        ),
    )


def limpiar_perfiles_expirados():

    ahora = monotonic()

    expirados = [
        clave
        for clave, (_, vencimiento) in perfiles.items()
        if vencimiento <= ahora
    ]

    for clave in expirados:
        perfiles.pop(clave, None)


def recuperar_perfil(request: Request):

    identificador = request.cookies.get(COOKIE)

    with bloqueo:

        limpiar_perfiles_expirados()

        registro = perfiles.get(identificador)

        return registro[0] if registro else None


def respuesta_publica(perfil, activo):

    configuracion = revisar_configuracion()

    return PerfilRespuesta(
        ambiente="UAT",
        origen="SESION" if activo else "ENV",
        perfil_activo=activo,
        id_terminal=perfil.id_terminal,
        id_sucursal=perfil.id_sucursal,
        serial_number=perfil.serial_number,
        client_id_configurado=bool(
            perfil.client_id.strip()
        ),
        client_secret_configurado=bool(
            perfil.client_secret.strip()
        ),
        url_uat_autorizada=(
            configuracion.url_uat_autorizada
        ),
    )


@router.get(
    "/perfil",
    response_model=PerfilRespuesta,
)
def obtener_perfil(
    request: Request,
    response: Response,
):

    response.headers["Cache-Control"] = "no-store"

    perfil = recuperar_perfil(request)

    if perfil is not None:
        return respuesta_publica(perfil, True)

    if request.cookies.get(COOKIE):
        response.delete_cookie(COOKIE, path="/")

    return respuesta_publica(
        perfil_inicial(),
        False,
    )


@router.post(
    "/perfil",
    response_model=PerfilRespuesta,
)
async def guardar_perfil(
    request: Request,
    response: Response,
):

    origen = request.headers.get("origin")

    if origen and origen not in ORIGENES:
        raise HTTPException(
            status_code=403,
            detail="Origen no autorizado.",
        )

    tipo = request.headers.get(
        "content-type", ""
    ).split(";")[0].strip().lower()

    if tipo != "application/json":
        raise HTTPException(
            status_code=415,
            detail="Se requiere contenido JSON.",
        )

    try:

        datos = PerfilCrear.model_validate(
            await request.json()
        )

    except (ValueError, TypeError):

        raise HTTPException(
            status_code=422,
            detail="Datos de configuracion invalidos.",
        ) from None

    identificador_anterior = request.cookies.get(
        COOKIE
    )

    actual = recuperar_perfil(request)

    if (
        datos.perfil_activo_esperado is not None
        and datos.perfil_activo_esperado != (actual is not None)
    ):
        raise HTTPException(
            status_code=409,
            detail="La sesion cambio o expiro. Actualiza el perfil.",
        )

    if identificador_anterior and actual is None:

        raise HTTPException(
            status_code=409,
            detail=(
                "La sesion ha expirado. "
                "Actualiza la configuracion."
            ),
        )

    if actual is None:
        actual = perfil_inicial()

    if datos.conservar_credenciales:

        if (
            datos.client_id is not None
            or datos.client_secret is not None
        ):

            raise HTTPException(
                status_code=422,
                detail="Seleccion de credenciales invalida.",
            )

        client_id = actual.client_id
        client_secret = actual.client_secret

    else:

        client_id = datos.client_id or ""

        client_secret = (
            datos.client_secret.get_secret_value()
            if datos.client_secret is not None
            else ""
        )

    if not all([
        client_id.strip(),
        client_secret.strip(),
        datos.id_terminal.strip(),
        datos.serial_number.strip(),
    ]):

        raise HTTPException(
            status_code=422,
            detail="Configuracion incompleta.",
        )

    perfil = PerfilGetnet(
        client_id=client_id,
        client_secret=client_secret,
        id_terminal=datos.id_terminal.strip(),
        id_sucursal=datos.id_sucursal,
        serial_number=datos.serial_number.strip(),
    )

    identificador = token_urlsafe(32)

    with bloqueo:

        limpiar_perfiles_expirados()

        if (
            identificador_anterior
            and identificador_anterior not in perfiles
        ):

            raise HTTPException(
                status_code=409,
                detail="La configuracion anterior ya no esta vigente.",
            )

        if (
            not identificador_anterior
            and len(perfiles) >= 32
        ):

            raise HTTPException(
                status_code=503,
                detail="Limite de sesiones alcanzado.",
            )

        perfiles.pop(
            identificador_anterior,
            None,
        )

        perfiles[identificador] = (
            perfil,
            monotonic() + DURACION,
        )

    response.set_cookie(
        key=COOKIE,
        value=identificador,
        max_age=DURACION,
        httponly=True,
        samesite="strict",
        secure=False,
        path="/",
    )

    response.headers["Cache-Control"] = "no-store"

    return respuesta_publica(perfil, True)


# --------------------------------------------------
# RF01 - VERIFICACION DE CONEXION POS UAT
# --------------------------------------------------

from datetime import datetime, timezone
from app.services import getnet
from app.routers.integracion_getnet import validar_url_https

bloqueo_conexion = Lock()


class ConexionRespuesta(BaseModel):

    ambiente: str = "UAT"
    estado: str
    connected: bool | None = None
    id_pos_txs: str | None = None
    response_code: str | None = None
    response_message: str
    fecha: datetime


@router.post(
    "/conexion/verificar",
    response_model=ConexionRespuesta,
)
def verificar_conexion(
    request: Request,
    response: Response,
):

    response.headers["Cache-Control"] = "no-store"

    origen = request.headers.get("origin")

    if origen and origen not in ORIGENES:
        raise HTTPException(
            status_code=403,
            detail="Origen no autorizado.",
        )

    if not bloqueo_conexion.acquire(blocking=False):
        raise HTTPException(
            status_code=429,
            detail="Existe una prueba de conexion en curso.",
        )

    try:

        perfil = recuperar_perfil(request)

        if perfil is None:
            raise HTTPException(
                status_code=409,
                detail="Guarda un perfil temporal vigente.",
            )

        base_url = os.getenv(
            "GETNET_BASE_URL", ""
        ).rstrip("/")

        autorizada = os.getenv(
            "GETNET_UAT_BASE_URL_AUTORIZADA", ""
        ).rstrip("/")

        if not (
            validar_url_https(base_url)
            and validar_url_https(autorizada)
            and base_url == autorizada
        ):
            raise HTTPException(
                status_code=409,
                detail="Ambiente UAT no autorizado.",
            )

        if not all(
            valor.strip()
            for valor in (
                perfil.client_id,
                perfil.client_secret,
                perfil.id_terminal,
                perfil.id_sucursal,
                perfil.serial_number,
            )
        ) or not perfil.id_sucursal.isdecimal():
            raise HTTPException(
                status_code=409,
                detail="Configuracion incompleta o invalida.",
            )

        try:

            resultado = getnet.verificar_conexion_pos(
                client_id=perfil.client_id,
                client_secret=perfil.client_secret,
                id_terminal=perfil.id_terminal,
                id_sucursal=perfil.id_sucursal,
                serial_number=perfil.serial_number,
                base_url=base_url,
            )

            if not isinstance(resultado, dict):
                raise ValueError("Respuesta invalida")

        except (
            getnet.GetnetError,
            ValueError,
            TypeError,
            AttributeError,
        ):

            return ConexionRespuesta(
                estado="INDETERMINADO",
                response_message=(
                    "No fue posible confirmar la conexion. "
                    "No se realizaron reintentos."
                ),
                fecha=datetime.now(timezone.utc),
            )

        conectado = resultado.get("connected")
        codigo = str(resultado.get("response_code"))
        operacion = str(resultado.get("id_pos_txs"))

        if not (
            codigo.isascii()
            and codigo.lstrip("-").isdigit()
            and len(codigo) <= 16
        ):
            codigo = None

        if not (
            operacion.isascii()
            and operacion.isdigit()
            and len(operacion) <= 40
        ):
            operacion = None

        if conectado is True and codigo == "0":

            estado = "CONECTADO"
            mensaje = "Conexion POS Getnet UAT exitosa."
            conexion = True

        elif conectado is False:

            estado = "NO_CONECTADO"
            mensaje = "El POS informa que no esta conectado."
            conexion = False

        else:

            estado = "INDETERMINADO"
            mensaje = "No se pudo confirmar la conexion."
            conexion = None

        return ConexionRespuesta(
            estado=estado,
            connected=conexion,
            id_pos_txs=operacion,
            response_code=codigo,
            response_message=mensaje,
            fecha=datetime.now(timezone.utc),
        )

    finally:

        bloqueo_conexion.release()

