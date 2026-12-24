import json
import os
import re
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.intento_pago import IntentoPago
from app.models.producto import Producto
from app.models.venta import Venta
from app.routers.pagos import crear_intento_pago
from app.routers.perfiles_getnet import ORIGENES, bloqueo_conexion
from app.routers.ventas import crear_venta
from app.schemas.pago import IntentoPagoCrear
from app.schemas.venta import ItemVentaCrear, VentaCrear

from . import entorno
from .cierre_comercial import confirmar as confirmar_cierre
from .manual import OPS, Regla, entero, exigir
from .modelo import Registro
from .servicio import MOTIVOS, ejecutar, recibir_aviso


def local(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    origen = request.headers.get("origin")
    if (
        request.url.hostname not in ("localhost", "127.0.0.1")
        or request.client is None
        or request.client.host not in ("127.0.0.1", "::1", "testclient")
        or ((request.method == "POST" or origen) and origen not in ORIGENES)
    ):
        raise HTTPException(403, "Usa SmartPOS desde el frontend local.")


BASE = "/integracion-getnet/comandos"
router = APIRouter(prefix=BASE, tags=["Pruebas C2C 1.16"], dependencies=[Depends(local)])
avisos = APIRouter(prefix=BASE, tags=["Recepción C2C"])


def controlar(db, accion, *args):
    try:
        return accion(*args)
    except Regla as ex:
        db.rollback()
        raise HTTPException(409, str(ex)) from None
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            503, "Revisa PostgreSQL y la tabla c2c_operaciones. No repitas el envío."
        ) from None


def cargar(request, db, selector):
    c = entorno.contexto(request, selector)
    actuales, productos = [], []
    if c.origen == "UAT":
        consulta = (
            select(IntentoPago)
            .join(Venta)
            .where(
                IntentoPago.estado == "CREADO",
                Venta.estado == "PENDIENTE",
                IntentoPago.monto == Venta.total,
                IntentoPago.fecha_inicio_envio.is_(None),
                IntentoPago.id_transaccion_getnet.is_(None),
            )
            .order_by(IntentoPago.id.desc())
            .limit(100)
        )
        actuales = [
            dict(intento=i.id, venta=i.venta_id, monto=i.monto) for i in db.scalars(consulta)
        ]
        productos = [
            dict(id=p.id, nombre=p.nombre, precio=p.precio)
            for p in db.scalars(
                select(Producto)
                .where(
                    Producto.activo.is_(True),
                    Producto.stock_actual > 0,
                    Producto.precio > 0,
                )
                .order_by(Producto.nombre)
                .limit(200)
            )
        ]
    base = select(Registro).where(Registro.pos == c.alcance)
    ultimas = db.scalars(base.order_by(Registro.fecha.desc()).limit(50)).all()
    recuento = db.execute(
        select(Registro.clave, func.count(Registro.folio))
        .where(Registro.pos == c.alcance)
        .group_by(Registro.clave)
    ).all()
    return dict(
        sesion=c.sesion,
        origen=c.origen,
        terminal=c.alias,
        intentos=actuales,
        productos=productos,
        webhook=bool(entorno.url_aviso(c)),
        motivos=MOTIVOS,
        catalogo=[op.ficha(k) for k, op in OPS.items()],
        historial=[r.publico() for r in ultimas],
        conteo=dict(recuento),
    )


@router.get("/panel")
def panel(request: Request, selector: str = "", db: Session = Depends(get_db)):
    return controlar(db, cargar, request, db, selector)


async def objeto(request):
    if request.headers.get("content-type", "").lower().split(";")[0].strip() != "application/json":
        raise HTTPException(415, "Se espera JSON.")
    bruto = bytearray()
    async for bloque in request.stream():
        if len(bruto) + len(bloque) > 1024 * 1024:
            raise HTTPException(413, "Contenido demasiado grande.")
        bruto.extend(bloque)
    try:

        def unico(pares):
            d = dict(pares)
            if len(d) != len(pares):
                raise ValueError
            return d

        datos = json.loads(bruto, object_pairs_hook=unico)
        if type(datos) is not dict:
            raise ValueError
        return datos
    except (ValueError, TypeError, RecursionError):
        raise HTTPException(422, "Objeto JSON no válido.") from None


def despachar(request, db, clave, datos):
    selector = datos.get("selector", "")
    exigir(isinstance(selector, str) and len(selector) <= 64, "Selección inválida.")
    c = entorno.contexto(request, selector)
    if not bloqueo_conexion.acquire(blocking=False):
        raise HTTPException(429, "Hay una prueba en curso. Espera a que finalice.")
    try:
        return ejecutar(db, c, clave, datos)
    finally:
        bloqueo_conexion.release()


@router.post("/ejecutar/{clave}")
async def enviar(clave: str, request: Request, db: Session = Depends(get_db)):
    datos = await objeto(request)
    return await run_in_threadpool(controlar, db, despachar, request, db, clave, datos)


def cierre(request, db, datos):
    exigir(set(datos) == {"folio", "sesion", "selector", "confirmacion"}
           and isinstance(datos["folio"], str) and len(datos["folio"]) == 36
           and isinstance(datos["selector"], str) and len(datos["selector"]) <= 64,
           "Solicitud de cierre comercial inválida.")
    c = entorno.contexto(request, datos["selector"])
    exigir(c.origen == "UAT" and datos["sesion"] == c.sesion
           and datos["confirmacion"] == "CONFIRMAR CIERRE UAT",
           "Verifica el perfil, el terminal y la confirmación comercial UAT.")
    if not bloqueo_conexion.acquire(blocking=False):
        raise HTTPException(429, "Hay una prueba en curso. Espera a que finalice.")
    try:
        return confirmar_cierre(db, c, datos["folio"])
    finally:
        bloqueo_conexion.release()


@router.post("/confirmar-venta")
async def confirmar_venta(request: Request, db: Session = Depends(get_db)):
    datos = await objeto(request)
    return await run_in_threadpool(controlar, db, cierre, request, db, datos)


def nuevo(request, db, datos):
    c = entorno.contexto(request)
    exigir(
        c.origen == "UAT" and datos.get("sesion") == c.sesion,
        "Revisa tu perfil temporal UAT.",
    )
    exigir(
        set(datos) in ({"sesion", "venta"}, {"sesion", "producto", "cantidad"}),
        "Elige una venta o un producto.",
    )
    # Los servicios heredados hacen commit. Los SAVEPOINT dejan una sola
    # transacción exterior para la venta y su intento, sin llamar a Getnet.
    with Session(bind=db.connection(), join_transaction_mode="create_savepoint") as pasos:
        if "producto" in datos:
            producto = entero(datos["producto"], "producto", 1, 2147483647)
            cantidad = entero(datos["cantidad"], "cantidad", 1, 2147483647)
            venta = crear_venta(
                VentaCrear(items=[ItemVentaCrear(producto_id=producto, cantidad=cantidad)]),
                pasos,
            )["id"]
        else:
            venta = entero(datos.get("venta"), "venta", 1, 2147483647)
        res = crear_intento_pago(
            IntentoPagoCrear(venta_id=venta, clave_idempotencia="SP-C2C-" + secrets.token_hex(16)),
            pasos,
        )
        respuesta = {"intento": res.id, "venta": venta, "monto": res.monto}
    db.commit()
    return respuesta


@router.post("/intentos")
async def preparar_intento(request: Request, db: Session = Depends(get_db)):
    datos = await objeto(request)
    return await run_in_threadpool(controlar, db, nuevo, request, db, datos)


@avisos.post("/aviso/{token}", include_in_schema=False)
async def notificar(token: str, request: Request, db: Session = Depends(get_db)):
    valido = os.getenv("SMARTPOS_WEBHOOK_TOKEN", "")
    if (
        os.getenv("SMARTPOS_C2C_MODO") != "UAT"
        or not re.fullmatch("[A-Za-z0-9_-]{32,128}", valido)
        or not secrets.compare_digest(token.encode(), valido.encode())
    ):
        raise HTTPException(404)
    datos = await objeto(request)
    return await run_in_threadpool(controlar, db, recibir_aviso, db, datos, "UAT")
