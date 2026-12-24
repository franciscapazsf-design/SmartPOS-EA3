"""Vinculación a una sesión, sin recibir credenciales ni URL desde el cliente."""

import os
import re
from dataclasses import dataclass
from hashlib import sha256
from secrets import token_urlsafe
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit

import httpx

from app.routers import perfiles_getnet as perfiles

from .manual import Regla, exigir, keypos
from .simulador import DEMO, simulador

UAT = "https://api-uat-getnet-posintegrado.ione.cl"
_selecciones = {}
_lock = Lock()
_nonce = token_urlsafe(32)


def hash_id(*partes):
    return sha256("\x00".join(map(str, partes)).encode()).hexdigest()


@dataclass(repr=False)
class Contexto:
    origen: str
    base: str
    cliente: str
    secreto: str
    sesion: str
    pos: dict

    @property
    def alcance(self):
        return hash_id(
            self.origen,
            self.cliente,
            self.pos["idTerminal"],
            self.pos["idSucursal"],
            self.pos["serialNumber"],
        )

    @property
    def alias(self):
        return etiqueta(self.pos)


def etiqueta(pos):
    return f"POS •••{pos['idTerminal'][-3:]} · Suc. {pos['idSucursal']} · Serie •••{pos['serialNumber'][-3:]}"


def modo():
    valor = os.getenv("SMARTPOS_C2C_MODO", "SIMULADO")
    exigir(valor in ("SIMULADO", "UAT"), "SMARTPOS_C2C_MODO debe ser SIMULADO o UAT.")
    return valor


def contexto(request, selector=""):
    if modo() == "SIMULADO":
        c = Contexto(
            "SIMULADO",
            "https://simulador.invalid",
            "ficticio",
            "local",
            hash_id("ensayo", _nonce),
            DEMO.copy(),
        )
    else:
        base = os.getenv("GETNET_BASE_URL", "").rstrip("/")
        aprobada = os.getenv("GETNET_UAT_BASE_URL_AUTORIZADA", "").rstrip("/")
        exigir(
            base == aprobada == UAT,
            "Revisa la URL UAT y su autorización en el backend.",
        )
        p = perfiles.recuperar_perfil(request)
        exigir(
            p and p.client_id.strip() and p.client_secret.strip(),
            "Guarda un perfil temporal vigente en Integración C2C y actualiza el panel.",
        )
        exigir(re.fullmatch("[0-9]{1,6}", p.id_sucursal), "Revisa la sucursal del perfil.")
        pos = keypos(p.id_terminal, int(p.id_sucursal), p.serial_number)
        c = Contexto(
            "UAT",
            base,
            p.client_id,
            p.client_secret,
            hash_id(request.cookies[perfiles.COOKIE], _nonce),
            pos,
        )
    if selector:
        with _lock:
            dato = _selecciones.get(selector)
        exigir(
            dato and dato[0] == c.sesion and dato[1] > monotonic(),
            "La selección venció. Vuelve a listar los terminales.",
        )
        c.pos = dato[2].copy()
    return c


def opciones(c, terminales):
    lista = []
    with _lock:
        for k in list(_selecciones):
            if _selecciones[k][1] <= monotonic():
                del _selecciones[k]
        for pos in terminales:
            clave = hash_id(c.sesion, *pos.values())
            _selecciones[clave] = (c.sesion, monotonic() + 1800, pos)
            lista.append({"selector": clave, "nombre": etiqueta(pos)})
    return lista


def url_aviso(c):
    if c.origen == "SIMULADO":
        return "https://simulador.invalid/aviso"
    base = os.getenv("SMARTPOS_WEBHOOK_BASE", "").rstrip("/")
    token = os.getenv("SMARTPOS_WEBHOOK_TOKEN", "")
    try:
        u = urlsplit(base)
        if (
            u.scheme == "https"
            and u.hostname
            and not u.username
            and not u.password
            and not u.query
            and not u.fragment
            and not any(s.isspace() for s in base)
            and re.fullmatch(r"[A-Za-z0-9_-]{32,128}", token)
        ):
            return base + "/integracion-getnet/comandos/aviso/" + token
    except ValueError:
        pass
    return None


def cliente_http(c, escenario):
    transporte = (
        simulador.transporte(escenario)
        if c.origen == "SIMULADO"
        else httpx.HTTPTransport(retries=0)
    )
    return httpx.Client(
        base_url=c.base,
        transport=transporte,
        follow_redirects=False,
        timeout=httpx.Timeout(310, connect=10),
        trust_env=False,
    )


def login(c, cliente):
    try:
        res = cliente.post(
            "/api/postxs/auth",
            data={"clientId": c.cliente, "clientSecret": c.secreto},
            timeout=30,
        )
        res.raise_for_status()
        d = res.json()
        token = d["data"]["token"]
        if (
            type(d["code"]) is int
            and d["code"] == 1
            and d["status"] == "OK"
            and isinstance(token, str)
            and token.strip()
            and token.isascii()
            and token.isprintable()
        ):
            cliente.headers["Authorization"] = "Bearer " + token
            return
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        pass
    raise Regla("Falló la autenticación. El comando no se envió al POS.")
