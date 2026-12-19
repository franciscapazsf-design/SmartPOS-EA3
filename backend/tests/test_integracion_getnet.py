import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.routers.integracion_getnet import router
from app.services import getnet


RUTA_CONFIG = "/integracion-getnet/configuracion"

RUTA_AUTH = (
    "/integracion-getnet/autenticacion/verificar"
)


@pytest.fixture
def cliente(monkeypatch):

    configuracion = {
        "GETNET_BASE_URL":
            "https://uat.example.invalid",

        "GETNET_UAT_BASE_URL_AUTORIZADA":
            "https://uat.example.invalid",

        "GETNET_CLIENT_ID": "cliente-ficticio",
        "GETNET_CLIENT_SECRET": "secreto-ficticio",
        "GETNET_ID_TERMINAL": "terminal-ficticio",
        "GETNET_ID_SUCURSAL": "1",
        "GETNET_SERIAL_NUMBER": "serial-ficticio",
    }

    for clave, valor in configuracion.items():
        monkeypatch.setenv(clave, valor)

    def llamada_prohibida(*args, **kwargs):
        pytest.fail(
            "No debe existir una llamada real a Getnet"
        )

    monkeypatch.setattr(
        getnet,
        "autenticar_getnet",
        llamada_prohibida,
    )

    monkeypatch.setattr(
        getnet.httpx,
        "post",
        llamada_prohibida,
    )

    monkeypatch.setattr(
        getnet.httpx,
        "get",
        llamada_prohibida,
    )

    app = FastAPI()
    app.include_router(router)

    with TestClient(app) as cliente_pruebas:
        yield cliente_pruebas


# TC-EA3-23
def test_configuracion_segura(cliente):

    respuesta = cliente.get(RUTA_CONFIG)

    assert respuesta.status_code == 200

    datos = respuesta.json()

    assert datos["ambiente_objetivo"] == "UAT"
    assert datos["url_configurada"] is True
    assert datos["url_uat_autorizada"] is True
    assert datos["credenciales_configuradas"] is True
    assert datos["terminal_configurado"] is True
    assert datos["listo_para_autenticar"] is True

    for dato_reservado in (
        "secreto-ficticio",
        "cliente-ficticio",
        "terminal-ficticio",
        "serial-ficticio",
        "https://uat.example.invalid",
    ):
        assert dato_reservado not in respuesta.text


# TC-EA3-24, 25 y 26
@pytest.mark.parametrize(
    "base,autorizada",
    [
        (
            "https://otro.example.invalid",
            "https://uat.example.invalid",
        ),
        (
            "https://uat.example.invalid",
            "",
        ),
        (
            "http://uat.example.invalid",
            "http://uat.example.invalid",
        ),
    ],
)
def test_bloqueo_ambiente_no_autorizado(
    cliente,
    monkeypatch,
    base,
    autorizada,
):

    monkeypatch.setenv("GETNET_BASE_URL", base)

    monkeypatch.setenv(
        "GETNET_UAT_BASE_URL_AUTORIZADA",
        autorizada,
    )

    configuracion = cliente.get(RUTA_CONFIG).json()

    assert configuracion["url_uat_autorizada"] is False

    assert configuracion[
        "listo_para_autenticar"
    ] is False

    respuesta = cliente.post(RUTA_AUTH)

    assert respuesta.status_code == 409


# TC-EA3-27
def test_bloqueo_sin_credenciales(
    cliente,
    monkeypatch,
):

    monkeypatch.delenv(
        "GETNET_CLIENT_SECRET",
        raising=False,
    )

    respuesta = cliente.post(RUTA_AUTH)

    assert respuesta.status_code == 409


# TC-EA3-28
def test_autenticacion_sin_exponer_token(
    cliente,
    monkeypatch,
):

    def autenticacion_simulada():

        return {
            "autenticado": True,
            "token": "token-ficticio-reservado",
            "expires_in": 3600,
        }

    monkeypatch.setattr(
        getnet,
        "autenticar_getnet",
        autenticacion_simulada,
    )

    respuesta = cliente.post(RUTA_AUTH)

    assert respuesta.status_code == 200

    datos = respuesta.json()

    assert datos["autenticado"] is True
    assert datos["ambiente"] == "UAT"

    assert "token" not in datos
    assert "token-ficticio-reservado" not in respuesta.text


# TC-EA3-29
def test_error_autenticacion_sanitizado(
    cliente,
    monkeypatch,
):

    def autenticacion_fallida():

        raise getnet.GetnetError(
            "detalle-interno-reservado"
        )

    monkeypatch.setattr(
        getnet,
        "autenticar_getnet",
        autenticacion_fallida,
    )

    respuesta = cliente.post(RUTA_AUTH)

    assert respuesta.status_code == 502

    assert (
        "detalle-interno-reservado"
        not in respuesta.text
    )


# TC-EA3-30
def test_autenticacion_sin_token_valido(
    cliente,
    monkeypatch,
):

    monkeypatch.setattr(
        getnet,
        "autenticar_getnet",
        lambda: {
            "autenticado": True,
            "token": "",
        },
    )

    respuesta = cliente.post(RUTA_AUTH)

    assert respuesta.status_code == 502

