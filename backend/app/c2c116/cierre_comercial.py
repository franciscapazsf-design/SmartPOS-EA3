"""Confirmación comercial C2C. Nunca inicia otra venta ni acepta un resultado del navegador."""

import httpx
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.models.intento_pago import IntentoPago
from app.models.venta import Venta
from app.services.cierre_venta import CierreVentaError, cerrar_venta_pagada
from app.services.conciliacion_pago_cloud import ConciliacionPagoCloudError

from . import entorno
from .manual import Regla, exigir
from .modelo import Registro
from .respuestas import campos, interpretar, recibo, num

ESTADOS_APROBATORIOS = ("APROBADA_POS", "RECUPERADA_POS")


def registro_venta(db, c, folio):
    exigir(c.origen == "UAT" and db.get_bind().dialect.name == "postgresql",
           "Solo se confirma el cierre comercial de pruebas UAT con PostgreSQL.")
    fila = db.get(Registro, folio)
    exigir(fila and fila.pos == c.alcance and fila.origen == "UAT" and fila.clave == "sale",
           "No se encontró una venta UAT del terminal seleccionado.")
    exigir(fila.estado in ESTADOS_APROBATORIOS and fila.resumen.get("codigoPOS") == 0,
           "La venta todavía no tiene aprobación técnica validada.")
    intento = db.get(IntentoPago, fila.intento_id) if fila.intento_id else None
    venta = db.get(Venta, intento.venta_id) if intento else None
    exigir(
        intento and venta and intento.fecha_inicio_envio is not None
        and isinstance(fila.referencia, str) and fila.referencia.isascii()
        and fila.referencia.isdecimal() and int(fila.referencia) > 0
        and fila.referencia == intento.id_transaccion_getnet
        and fila.esperado.get("ticketNumber") == intento.ticket_number
        == f"SMARTPOS-{venta.id}-{intento.id}"
        and fila.correlacion == f"SP-V{venta.id}-I{intento.id}"
        and type(intento.monto) is int and intento.monto == venta.total
        and intento.monto > 0 and fila.esperado.get("montoSolicitado") == intento.monto,
        "Las referencias comerciales no coinciden con el registro técnico.",
    )
    return fila, intento, venta


def conciliar_perfil(db, intento_id, c, cliente, folio):
    """Consulta Cloud con el perfil activo, utilizando solo referencias persistidas."""
    try:
        fila, intento, venta = registro_venta(db, c, folio)
        exigir(intento.id == intento_id and intento.estado == "VERIFICACION_PENDIENTE"
               and venta.estado == "PENDIENTE", "La venta ya no está pendiente de confirmación.")
        # No confirmar una venta anterior a una posible anulación/devolución en el mismo equipo.
        # La asociación de reversiones no forma parte del cierre de venta.
        reversion = db.scalar(select(Registro.folio).where(
            Registro.pos == c.alcance, Registro.origen == "UAT",
            Registro.fecha >= fila.fecha, Registro.clave.in_(("refund", "return")),
            Registro.estado.not_in(("RECHAZADA_POS", "CANCELADA_POS")),
        ).limit(1))
        exigir(not reversion, "Hay reversiones posteriores. Requiere revisión comercial.")
        tx = fila.referencia
        esperado = dict(idPosTxs=tx, ticket=intento.ticket_number, montos=[intento.monto],
                        soloConsulta=True, funcionOriginal=100, codigoOriginal=0,
                        operacionOriginal=fila.resumen.get("operationId"))
        # Referencias capturadas antes de GET, sin inventar idPosTxs/customId si la API plana
        # de la pág. 63 no los contiene. Si se reciben, deben corresponder exactamente.
        venta_id, monto, ticket = venta.id, intento.monto, intento.ticket_number
        resp = cliente.get("/api/postxs/" + tx, timeout=30)
        resp.raise_for_status()
        original = resp.json()
        env = campos(original)
        exigir(env.get("code") == 1 and env.get("status") == "OK", "Cloud aún no confirma el pago.")
        datos = campos(env.get("data"))
        tx_devuelto = recibo(original)
        exigir(tx_devuelto is None or tx_devuelto == tx, "Cloud devolvió otra transacción.")
        if "customid" in datos:
            exigir(datos["customid"] == fila.correlacion, "Cloud devolvió otra referencia.")
        r = campos(datos["response"]) if isinstance(datos.get("response"), dict) else datos
        if "idpostxs" in r:
            exigir(str(num(r["idpostxs"], True)) == tx, "Cloud devolvió otra transacción.")
        if "customid" in r:
            exigir(r["customid"] == fila.correlacion, "Cloud devolvió otra referencia.")
        if "terminalid" in r:
            exigir(str(r["terminalid"]) == c.pos["idTerminal"], "Cloud devolvió otro terminal.")
        resultado = interpretar("cloud", original, esperado)
        exigir(resultado.get("estado") == "CONSULTA_VERIFICADA"
               and resultado.get("referenciaValidada") is True
               and resultado.get("funcion") == 100
               and resultado.get("codigoPOS") == 0
               and resultado.get("monto") == monto
               and bool(resultado.get("operationId")),
               "Cloud no entregó aprobación, monto y ticket consistentes.")
        # Adaptación interna a las validaciones ya exigidas por cierre_venta_pagada.
        return dict(venta_id=venta_id, intento_id=intento_id, id_pos_txs=tx,
                    estado_consulta="FINALIZADA", resultado_pos="APROBADO", response_code=0,
                    resultado_pos_aprobatorio=True, identidad_consulta_vinculada=True,
                    monto_validado=True, ticket_validado=True,
                    monto_conciliado=monto, ticket_conciliado=ticket)
    except (httpx.HTTPError, ValueError, KeyError, TypeError, Regla):
        raise ConciliacionPagoCloudError("Cloud no confirmó una aprobación consistente. No reenviar SALE.") from None


def confirmar(db, c, folio, cliente=None):
    fila, intento, venta = registro_venta(db, c, folio)
    intento_id, venta_id = intento.id, venta.id
    total = venta.total
    estado = "PENDIENTE"
    mensaje = "Pago aprobado en POS; cierre comercial pendiente. No reenviar SALE."
    if intento.estado == "APROBADO" and venta.estado == "PAGADA":
        estado, mensaje = "CONFIRMADA", "Venta ya registrada. No se repitió el descuento de stock."
    elif intento.estado == "VERIFICACION_PENDIENTE" and venta.estado == "PENDIENTE":
        def finalizar(http):
            return cerrar_venta_pagada(
                db, intento_id,
                consultar=lambda db, intento_id: conciliar_perfil(db, intento_id, c, http, folio),
            )
        try:
            if cliente is None:
                with entorno.cliente_http(c, "normal") as http:
                    entorno.login(c, http)
                    finalizar(http)
            else:
                finalizar(cliente)
            estado, mensaje = "CONFIRMADA", "Venta registrada, pago aprobado e inventario actualizado."
        except (CierreVentaError, Regla, SQLAlchemyError) as error:
            db.rollback()
            # No afirmar que falló si otra confirmación concurrente ya se consolidó.
            i = db.get(IntentoPago, intento_id)
            v = db.get(Venta, venta_id)
            if i and v and i.estado == "APROBADO" and v.estado == "PAGADA":
                estado, mensaje = "CONFIRMADA", "Venta ya registrada. No se repitió el descuento de stock."
            else:
                mensaje = ("No se pudo completar el cierre comercial. Revisa Cloud, las referencias "
                           "y el stock. No reenviar SALE.")
                if isinstance(error, CierreVentaError):
                    if str(error).startswith("Stock insuficiente"):
                        mensaje = "Pago aprobado, pero stock insuficiente. Revisa el inventario. NO reenviar SALE."
                    elif str(error) == "La venta no contiene productos":
                        mensaje = "Pago aprobado, pero la venta no contiene productos registrados. NO reenviar SALE."
    fila = db.scalar(select(Registro).where(Registro.folio == folio).with_for_update())
    fila.resumen = {**fila.resumen, "cierreComercial": dict(
        estado=estado, venta=venta_id, intento=intento_id, total=total, mensaje=mensaje,
    )}
    db.commit()
    return fila.publico()
