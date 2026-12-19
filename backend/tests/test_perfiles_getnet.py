import os

import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.routers import perfiles_getnet as modulo
from app.services import getnet


RUTA = "/integracion-getnet/perfil"

ORIGEN = {
    "Origin": "http://localhost:5173"
}


@pytest.fixture
def aplicacion(monkeypatch):

    configuracion = {
        "GETNET_BASE_URL":
            "https://uat.example.invalid",
        "GETNET_UAT_BASE_URL_AUTORIZADA":
            "https://uat.example.invalid",
        "GETNET_CLIENT_ID": "cliente-inicial",
        "GETNET_CLIENT_SECRET": "secreto-inicial",
        "GETNET_ID_TERMINAL": "terminal-inicial",
        "GETNET_ID_SUCURSAL": "1",
        "GETNET_SERIAL_NUMBER": "serie-inicial",
    }

    for clave, valor in configuracion.items():
        monkeypatch.setenv(clave, valor)

    monkeypatch.setattr(modulo, "perfiles", {})

    def llamada_prohibida(*args, **kwargs):
        pytest.fail("No se permite comunicacion real")

    monkeypatch.setattr(
        getnet, "autenticar_getnet",
        llamada_prohibida
    )

    monkeypatch.setattr(
        getnet.httpx, "post",
        llamada_prohibida
    )

    monkeypatch.setattr(
        getnet.httpx, "get",
        llamada_prohibida
    )

    app = FastAPI()
    app.include_router(modulo.router)

    return app


@pytest.fixture
def cliente(aplicacion):

    with TestClient(aplicacion) as client:
        yield client


def datos_perfil(**cambios):

    datos = {
        "id_terminal": "terminal-prueba",
        "id_sucursal": "2",
        "serial_number": "serie-prueba",
        "conservar_credenciales": True,
    }

    datos.update(cambios)

    return datos


def guardar(cliente, **cambios):

    return cliente.post(
        RUTA,
        json=datos_perfil(**cambios),
        headers=ORIGEN,
    )


# TC-EA3-31
def test_perfil_inicial_seguro(cliente):

    respuesta = cliente.get(RUTA)

    assert respuesta.status_code == 200

    datos = respuesta.json()

    assert datos["origen"] == "ENV"
    assert datos["perfil_activo"] is False
    assert datos["id_terminal"] == "terminal-inicial"
    assert datos["client_id_configurado"] is True
    assert datos["client_secret_configurado"] is True

    assert "cliente-inicial" not in respuesta.text
    assert "secreto-inicial" not in respuesta.text
    assert "no-store" in respuesta.headers["cache-control"]


# TC-EA3-32
def test_cambiar_terminal_conservar_credenciales(cliente):

    respuesta = guardar(cliente)

    assert respuesta.status_code == 200
    assert respuesta.json()["perfil_activo"] is True
    assert respuesta.json()["origen"] == "SESION"

    consulta = cliente.get(RUTA).json()

    assert consulta["id_terminal"] == "terminal-prueba"
    assert consulta["id_sucursal"] == "2"
    assert consulta["serial_number"] == "serie-prueba"

    identificador = cliente.cookies.get(modulo.COOKIE)

    perfil, _ = modulo.perfiles[identificador]

    assert perfil.client_id == "cliente-inicial"
    assert perfil.client_secret == "secreto-inicial"


# TC-EA3-33
def test_reemplazar_credenciales_sin_exponerlas(cliente):

    respuesta = guardar(
        cliente,
        conservar_credenciales=False,
        client_id="cliente-nuevo",
        client_secret="secreto-nuevo",
    )

    assert respuesta.status_code == 200

    identificador = cliente.cookies.get(modulo.COOKIE)

    perfil, _ = modulo.perfiles[identificador]

    assert perfil.client_id == "cliente-nuevo"
    assert perfil.client_secret == "secreto-nuevo"

    for resultado in (
        respuesta,
        cliente.get(RUTA),
    ):
        assert "cliente-nuevo" not in resultado.text
        assert "secreto-nuevo" not in resultado.text

    cookie = respuesta.headers["set-cookie"].lower()

    assert "httponly" in cookie
    assert "samesite=strict" in cookie

    assert "secreto-nuevo" not in cookie


# TC-EA3-34
def test_aislamiento_entre_sesiones(aplicacion):

    with TestClient(aplicacion) as cliente_a:
        with TestClient(aplicacion) as cliente_b:

            assert guardar(
                cliente_a,
                id_terminal="terminal-a",
            ).status_code == 200

            assert guardar(
                cliente_b,
                id_terminal="terminal-b",
            ).status_code == 200

            assert cliente_a.get(RUTA).json()[
                "id_terminal"
            ] == "terminal-a"

            assert cliente_b.get(RUTA).json()[
                "id_terminal"
            ] == "terminal-b"

            assert (
                cliente_a.cookies.get(modulo.COOKIE)
                != cliente_b.cookies.get(modulo.COOKIE)
            )


# TC-EA3-35
def test_no_modifica_configuracion_global(cliente):

    variables = (
        "GETNET_BASE_URL",
        "GETNET_CLIENT_ID",
        "GETNET_CLIENT_SECRET",
        "GETNET_ID_TERMINAL",
        "GETNET_ID_SUCURSAL",
        "GETNET_SERIAL_NUMBER",
    )

    antes = {
        clave: os.getenv(clave)
        for clave in variables
    }

    respuesta = guardar(
        cliente,
        conservar_credenciales=False,
        client_id="otro-cliente",
        client_secret="otro-secreto",
    )

    assert respuesta.status_code == 200

    despues = {
        clave: os.getenv(clave)
        for clave in variables
    }

    assert antes == despues


# TC-EA3-36
def test_rechazar_credenciales_incompletas(cliente):

    respuesta = guardar(
        cliente,
        conservar_credenciales=False,
        client_id="cliente-nuevo",
        client_secret="",
    )

    assert respuesta.status_code == 422
    assert not modulo.perfiles


# TC-EA3-37
def test_rechazar_sucursal_invalida(cliente):

    respuesta = guardar(
        cliente,
        id_sucursal="ABC",
    )

    assert respuesta.status_code == 422
    assert not modulo.perfiles


# TC-EA3-38
def test_rechazar_cambio_de_url_desde_frontend(cliente):

    respuesta = guardar(
        cliente,
        base_url="https://otro.example.invalid",
    )

    assert respuesta.status_code == 422
    assert not modulo.perfiles


# TC-EA3-39
def test_rechazar_origen_externo(cliente):

    respuesta = cliente.post(
        RUTA,
        json=datos_perfil(),
        headers={
            "Origin": "https://externo.example.invalid"
        },
    )

    assert respuesta.status_code == 403
    assert not modulo.perfiles


# TC-EA3-40
def test_expiracion_del_perfil(cliente, monkeypatch):

    reloj = [1000.0]

    monkeypatch.setattr(
        modulo,
        "monotonic",
        lambda: reloj[0],
    )

    assert guardar(cliente).status_code == 200

    assert cliente.get(RUTA).json()[
        "perfil_activo"
    ] is True

    reloj[0] += modulo.DURACION + 1

    respuesta = cliente.get(RUTA)

    assert respuesta.status_code == 200
    assert respuesta.json()["perfil_activo"] is False
    assert respuesta.json()["origen"] == "ENV"
    assert not modulo.perfiles


# TC-EA3-41
def test_no_reutilizar_env_tras_perder_sesion(cliente):

    assert guardar(cliente).status_code == 200

    cliente.cookies.clear()

    respuesta = guardar(
        cliente,
        perfil_activo_esperado=True,
    )

    assert respuesta.status_code == 409



# --------------------------------------------------
# RF01 - PRUEBAS AUTOMATIZADAS POLL 106
# --------------------------------------------------

RUTA_POLL = "/integracion-getnet/conexion/verificar"


@pytest.fixture
def cliente_poll(cliente, monkeypatch):

    def llamada_prohibida(*args, **kwargs):
        pytest.fail("No se esperaba ejecutar POLL")

    monkeypatch.setattr(
        getnet,
        "verificar_conexion_pos",
        llamada_prohibida,
    )

    return cliente


@pytest.mark.parametrize(
    "conectado,codigo,estado,confirmado",
    [
        (True, 0, "CONECTADO", True),
        (False, 1, "NO_CONECTADO", False),
        (True, 5, "INDETERMINADO", None),
        (None, None, "INDETERMINADO", None),
        (True, None, "INDETERMINADO", None),
    ],
)
def test_poll_resultados(
    cliente_poll,
    monkeypatch,
    conectado,
    codigo,
    estado,
    confirmado,
):

    assert guardar(cliente_poll).status_code == 200

    llamadas = []

    def poll_simulado(**kwargs):

        llamadas.append(kwargs)

        return {
            "id_pos_txs": 123456,
            "response_code": codigo,
            "response_message": "Respuesta ficticia",
            "connected": conectado,
        }

    monkeypatch.setattr(
        getnet,
        "verificar_conexion_pos",
        poll_simulado,
    )

    respuesta = cliente_poll.post(
        RUTA_POLL,
        headers=ORIGEN,
    )

    assert respuesta.status_code == 200

    datos = respuesta.json()

    assert datos["ambiente"] == "UAT"
    assert datos["estado"] == estado
    assert datos["connected"] is confirmado
    assert datos["id_pos_txs"] == "123456"
    assert datos["fecha"]
    assert len(llamadas) == 1


def test_poll_utiliza_perfil_temporal(
    cliente_poll,
    monkeypatch,
):

    variables = (
        "GETNET_BASE_URL",
        "GETNET_UAT_BASE_URL_AUTORIZADA",
        "GETNET_CLIENT_ID",
        "GETNET_CLIENT_SECRET",
        "GETNET_ID_TERMINAL",
        "GETNET_ID_SUCURSAL",
        "GETNET_SERIAL_NUMBER",
    )

    antes = {
        clave: os.getenv(clave)
        for clave in variables
    }

    assert guardar(
        cliente_poll,
        conservar_credenciales=False,
        client_id="cliente-poll",
        client_secret="secreto-poll",
    ).status_code == 200

    llamadas = []

    def poll_simulado(**kwargs):

        llamadas.append(kwargs)

        return {
            "id_pos_txs": 123456,
            "response_code": 0,
            "response_message": "token-ficticio-reservado",
            "connected": True,
        }

    monkeypatch.setattr(
        getnet,
        "verificar_conexion_pos",
        poll_simulado,
    )

    respuesta = cliente_poll.post(
        RUTA_POLL,
        headers=ORIGEN,
    )

    assert respuesta.status_code == 200
    assert respuesta.json()["estado"] == "CONECTADO"

    assert llamadas == [{
        "client_id": "cliente-poll",
        "client_secret": "secreto-poll",
        "id_terminal": "terminal-prueba",
        "id_sucursal": "2",
        "serial_number": "serie-prueba",
        "base_url": "https://uat.example.invalid",
    }]

    for reservado in (
        "cliente-poll",
        "secreto-poll",
        "token-ficticio-reservado",
    ):
        assert reservado not in respuesta.text

    assert "no-store" in respuesta.headers["cache-control"]

    despues = {
        clave: os.getenv(clave)
        for clave in variables
    }

    assert antes == despues


def test_poll_error_sin_reintentos(
    cliente_poll,
    monkeypatch,
):

    assert guardar(cliente_poll).status_code == 200

    llamadas = []

    def poll_fallido(**kwargs):

        llamadas.append(1)

        raise getnet.GetnetError(
            "detalle-interno-confidencial"
        )

    monkeypatch.setattr(
        getnet,
        "verificar_conexion_pos",
        poll_fallido,
    )

    respuesta = cliente_poll.post(
        RUTA_POLL,
        headers=ORIGEN,
    )

    assert respuesta.status_code == 200

    datos = respuesta.json()

    assert datos["estado"] == "INDETERMINADO"
    assert datos["connected"] is None
    assert datos["id_pos_txs"] is None
    assert datos["response_code"] is None

    assert "detalle-interno-confidencial" not in respuesta.text
    assert len(llamadas) == 1


def test_poll_rechaza_perfil_inexistente(
    cliente_poll,
):

    respuesta = cliente_poll.post(
        RUTA_POLL,
        headers=ORIGEN,
    )

    assert respuesta.status_code == 409


def test_poll_rechaza_perfil_expirado(
    cliente_poll,
    monkeypatch,
):

    reloj = [1000.0]

    monkeypatch.setattr(
        modulo,
        "monotonic",
        lambda: reloj[0],
    )

    assert guardar(cliente_poll).status_code == 200

    reloj[0] += modulo.DURACION + 1

    respuesta = cliente_poll.post(
        RUTA_POLL,
        headers=ORIGEN,
    )

    assert respuesta.status_code == 409
    assert not modulo.perfiles


def test_poll_rechaza_ambiente_no_autorizado(
    cliente_poll,
    monkeypatch,
):

    assert guardar(cliente_poll).status_code == 200

    monkeypatch.setenv(
        "GETNET_UAT_BASE_URL_AUTORIZADA",
        "https://otro.example.invalid",
    )

    respuesta = cliente_poll.post(
        RUTA_POLL,
        headers=ORIGEN,
    )

    assert respuesta.status_code == 409


def test_poll_rechaza_perfil_incompleto(
    cliente_poll,
    monkeypatch,
):

    from dataclasses import replace

    assert guardar(cliente_poll).status_code == 200

    identificador = cliente_poll.cookies.get(
        modulo.COOKIE
    )

    perfil, vencimiento = modulo.perfiles[
        identificador
    ]

    monkeypatch.setitem(
        modulo.perfiles,
        identificador,
        (
            replace(perfil, serial_number=""),
            vencimiento,
        ),
    )

    respuesta = cliente_poll.post(
        RUTA_POLL,
        headers=ORIGEN,
    )

    assert respuesta.status_code == 409


def test_poll_bloquea_solicitud_simultanea(
    cliente_poll,
):

    assert guardar(cliente_poll).status_code == 200

    assert modulo.bloqueo_conexion.acquire(
        blocking=False
    )

    try:

        respuesta = cliente_poll.post(
            RUTA_POLL,
            headers=ORIGEN,
        )

        assert respuesta.status_code == 429

    finally:

        modulo.bloqueo_conexion.release()


def test_poll_rechaza_origen_externo(
    cliente_poll,
):

    assert guardar(cliente_poll).status_code == 200

    respuesta = cliente_poll.post(
        RUTA_POLL,
        headers={
            "Origin": "https://externo.example.invalid"
        },
    )

    assert respuesta.status_code == 403


def test_poll_servicio_transporte_simulado(
    monkeypatch,
):

    llamadas = []

    def post_simulado(url, **kwargs):

        llamadas.append((url, kwargs))

        if url.endswith("/auth"):

            contenido = {
                "code": 1,
                "status": "OK",
                "data": {
                    "token": "token-ficticio",
                    "expires_in": 3600,
                },
            }

        elif url.endswith("/poll"):

            contenido = {
                "code": 1,
                "status": "OK",
                "data": {
                    "idPosTxs": 123456,
                    "response": {
                        "responseCode": 0,
                        "responseMessage": "Aprobado",
                        "connected": True,
                    },
                },
            }

        else:

            pytest.fail("Endpoint no autorizado")

        return getnet.httpx.Response(
            200,
            json=contenido,
            request=getnet.httpx.Request("POST", url),
        )

    def llamada_prohibida(*args, **kwargs):
        pytest.fail("No se esperaba otra llamada HTTP")

    monkeypatch.setattr(
        getnet.httpx,
        "post",
        post_simulado,
    )

    monkeypatch.setattr(
        getnet.httpx,
        "get",
        llamada_prohibida,
    )

    resultado = getnet.verificar_conexion_pos(
        client_id="cliente-ficticio",
        client_secret="secreto-ficticio",
        id_terminal="terminal-ficticio",
        id_sucursal="2",
        serial_number="serial-ficticio",
        base_url="https://uat.example.invalid",
    )

    assert resultado["connected"] is True
    assert resultado["response_code"] == 0
    assert resultado["id_pos_txs"] == 123456

    assert len(llamadas) == 2

    assert llamadas[0][0].endswith("/auth")
    assert llamadas[1][0].endswith("/poll")

    assert llamadas[0][1]["data"] == {
        "clientId": "cliente-ficticio",
        "clientSecret": "secreto-ficticio",
    }

    assert llamadas[1][1]["json"] == {
        "idTerminal": "terminal-ficticio",
        "idSucursal": 2,
        "serialNumber": "serial-ficticio",
        "command": 106,
    }

    assert llamadas[1][1]["headers"] == {
        "Authorization": "Bearer token-ficticio"
    }

