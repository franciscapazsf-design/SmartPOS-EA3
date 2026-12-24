"""Despacho de una sola solicitud por folio, con reserva previa y evidencia sanitizada."""

from secrets import token_hex
from uuid import UUID

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.models.intento_pago import IntentoPago
from app.models.venta import Venta
from app.services import procesamiento_pagos as pagos
from app.services.referencia_getnet import (
    ReferenciaGetnetError,
    validar_referencia_venta,
)

from . import entorno
from .cierre_comercial import confirmar as confirmar_cierre
from .manual import CONSULTAS, FINANCIERAS, OPS, Regla, exigir, parametros, solicitud
from .modelo import Registro
from .respuestas import campos, interpretar, recibo
from .simulador import simulador

PENDIENTES = (
    "RESERVADA",
    "INCIERTO",
    "INCONSISTENTE",
    "EN_PROCESO",
    "ENVIADA",
    "SIN_DETALLE",
)
MOTIVOS = ("Sin respuesta", "En proceso", "Diferencia de datos", "Prueba de consulta")


def consultar_vinculo(db, c, clave, v):
    if clave not in CONSULTAS:
        return None
    tx = str(v["idPosTxs"])
    # Un GET_TRANSACTION puede consultar operaciones distintas de una venta.
    anterior = db.scalar(
        select(Registro)
        .where(
            Registro.pos == c.alcance,
            Registro.clave.in_(FINANCIERAS),
            Registro.referencia == tx,
        )
        .order_by(Registro.fecha.desc())
    )
    # Las consultas no reenvían operaciones financieras. Una operación
    # finalizada puede volver a consultarse exclusivamente para inspección.
    return anterior


def reservar(db, c, clave, v, folio, asincrono, motivo, webhook):
    if clave == "close":
        pendiente = db.scalar(
            select(Registro.folio)
            .where(
                Registro.pos == c.alcance,
                Registro.clave.in_(FINANCIERAS),
                Registro.estado.in_(PENDIENTES),
            )
            .limit(1)
        )
        exigir(
            not pendiente,
            "Primero verifica las operaciones pendientes. El cierre borra el lote del POS.",
        )
        if c.origen == "UAT":
            anteriores = select(Registro.intento_id).where(
                Registro.origen == "UAT",
                Registro.clave == "sale",
                Registro.intento_id.is_not(None),
                Registro.estado.not_in(PENDIENTES),
            )
            pendiente_previo = db.scalar(
                select(IntentoPago.id)
                .where(
                    IntentoPago.estado.in_(("EN_PROCESO", "VERIFICACION_PENDIENTE")),
                    IntentoPago.fecha_inicio_envio.is_not(None),
                    IntentoPago.id.not_in(anteriores),
                )
                .limit(1)
            )
            exigir(
                not pendiente_previo,
                "Existen intentos enviados sin resolver. Revísalos antes del cierre.",
            )
    vinculo = consultar_vinculo(db, c, clave, v)
    if clave in CONSULTAS:
        exigir(motivo in MOTIVOS, "Elige un motivo de consulta.")
    else:
        motivo = None
    ref = "C" + token_hex(12)
    ticket = negocio = intento_id = None
    if clave == "sale":
        if c.origen == "UAT":
            intento_id = v["intento"]
            intento = pagos.reservar_intento_pago(db, intento_id)
            exigir(
                intento.monto == v["amount"],
                "El monto debe coincidir con la venta registrada.",
            )
            ticket = f"SMARTPOS-{intento.venta_id}-{intento.id}"
            ref = f"SP-V{intento.venta_id}-I{intento.id}"
            negocio = entorno.hash_id("sale", intento.id)
            pagos.registrar_ticket_pago(db, intento_id, ticket)
            pagos.registrar_inicio_envio(db, intento_id)
        else:
            ticket = "SIM-" + ref[1:17]
    if clave in ("refund", "return") and c.origen == "UAT":
        # Evita repetir un comprobante aun cambiando el folio de la petición.
        referencia = v.get("operationId") if clave == "refund" else v["authorizationCode"].upper()
        negocio = entorno.hash_id(c.alcance, clave, referencia)
    ruta, query, cuerpo = solicitud(clave, v, c.pos, ref, ticket, webhook)
    if intento_id:
        validar_referencia_venta(cuerpo, intento.venta_id, intento.id, intento.monto, ticket)
    seguro = {
        "customId": ref,
        **{
            k: v[k]
            for k in (
                "operationId",
                "idPosTxs",
                "printOnPos",
                "authType",
                "c2cMode",
                "idsucursal",
            )
            if k in v
        },
    }
    if clave in ("sale", "return"):
        seguro["montoSolicitado"] = v["amount"]
    if clave == "sale":
        seguro.update(
            ticketNumber=ticket,
            montos=sorted({v["amount"], v.get("amountWithValidation", v["amount"])}),
        )
    if clave == "sale" and v.get("amountWithValidation", v["amount"]) < v["amount"]:
        seguro["descuento"] = v["amountWithValidation"]
    if vinculo:
        seguro["vinculo"] = vinculo.folio
        if vinculo.estado not in PENDIENTES:
            seguro.update(
                soloConsulta=True,
                funcionOriginal=OPS[vinculo.clave].numero,
                codigoOriginal=vinculo.resumen.get("codigoPOS"),
                operacionOriginal=vinculo.resumen.get("operationId"),
            )
        if vinculo.clave == "sale":
            for campo in ("authType", "descuento"):
                if campo in vinculo.esperado:
                    seguro[campo] = vinculo.esperado[campo]
            seguro.update(
                ticket=vinculo.esperado["ticketNumber"],
                montos=vinculo.esperado["montos"],
            )
        else:
            seguro.update(
                funcionEsperada=OPS[vinculo.clave].numero,
                operacionEsperada=vinculo.esperado.get("operationId"),
            )
    if clave in CONSULTAS and c.origen == "UAT" and not vinculo:
        # El identificador externo puede corresponder a una prueba anterior.
        previo = db.scalar(
            select(IntentoPago).where(IntentoPago.id_transaccion_getnet == str(v["idPosTxs"]))
        )
        if previo:
            exigir(
                previo.estado == "VERIFICACION_PENDIENTE"
                and previo.ticket_number
                and previo.fecha_inicio_envio,
                "El intento no permite una consulta de recuperación.",
            )
            venta = db.get(Venta, previo.venta_id)
            exigir(
                venta and venta.estado == "PENDIENTE" and venta.total == previo.monto,
                "El importe o el estado de la venta no coincide.",
            )
            seguro.update(ticket=previo.ticket_number, montos=[previo.monto])
    registro = Registro(
        folio=folio,
        origen=c.origen,
        pos=c.alcance,
        clave=clave,
        motivo=motivo,
        intento_id=intento_id,
        correlacion=ref,
        negocio=negocio,
        ocupacion=c.alcance if OPS[clave].numero else None,
        asincrono=asincrono,
        estado="RESERVADA",
        esperado=seguro,
        resumen={"estado": "RESERVADA"},
    )
    db.add(registro)
    db.commit()  # La reserva y el inicio tienen que existir antes de tocar el POS.
    return ruta, query, cuerpo, seguro


def guardar(db, folio, resultado, referencia):
    fila = db.scalar(select(Registro).where(Registro.folio == folio).with_for_update())
    fila.ocupacion = None
    fila.referencia = referencia
    fila.estado = resultado["estado"]
    fila.resumen = resultado
    if fila.aviso and fila.aviso.get("idPosTxs") != referencia:
        fila.aviso = None
    if fila.intento_id:
        if referencia:
            intento = pagos.registrar_transaccion_getnet(db, fila.intento_id, referencia)
        else:
            intento = pagos.marcar_verificacion_pendiente(db, fila.intento_id)
        intento.detalle_estado = (
            "C2C: " + fila.estado + ". Revisar la ficha antes del cierre comercial."
        )
        if fila.estado in ("RECHAZADA_POS", "CANCELADA_POS"):
            intento.estado = "RECHAZADO"
    if fila.clave in CONSULTAS and "vinculo" in fila.esperado:
        anterior = db.scalar(
            select(Registro).where(Registro.folio == fila.esperado["vinculo"]).with_for_update()
        )
        if (
            anterior.estado in PENDIENTES
            and not fila.esperado.get("soloConsulta")
            and resultado.get("referenciaValidada")
            and fila.estado in ("RECUPERADA_POS", "RECHAZADA_POS", "CANCELADA_POS")
        ):
            anterior.estado = fila.estado
            anterior.resumen = {
                **anterior.resumen,
                "estado": fila.estado,
                "verificacion": folio,
                "codigoPOS": resultado["codigoPOS"],
            }
            if anterior.intento_id:
                intento = db.get(IntentoPago, anterior.intento_id, with_for_update=True)
                if intento.estado == "VERIFICACION_PENDIENTE":
                    intento.detalle_estado = (
                        "C2C: " + fila.estado + ". Consultado sin repetir venta."
                    )
                    if fila.estado in ("RECHAZADA_POS", "CANCELADA_POS"):
                        intento.estado = "RECHAZADO"
    db.flush()
    publico = fila.publico()
    db.commit()
    return publico


def recibir_aviso(db, datos, origen):
    tx = recibo(datos)
    exigir(tx is not None, "Falta el identificador del aviso.")
    data = campos(campos(datos)["data"])
    custom = data.get("customid")
    stmt = select(Registro).where(Registro.asincrono.is_(True), Registro.origen == origen)
    if custom is not None:
        exigir(type(custom) is str, "Referencia de aviso inválida.")
        stmt = stmt.where(Registro.correlacion == custom)
    else:
        stmt = stmt.where(Registro.referencia == tx)
    candidatos = db.scalars(stmt.with_for_update().limit(2)).all()
    exigir(len(candidatos) == 1, "Aviso sin coincidencia única.")
    item = candidatos[0]
    adelantado = item.estado == "RESERVADA" and custom == item.correlacion and not item.referencia
    exigir(
        adelantado or item.referencia == tx,
        "Operación pendiente de correlación o ID incorrecto.",
    )
    evento = interpretar(item.clave, datos, {**item.esperado, "viaAviso": True})
    exigir(
        "codigoPOS" in evento and evento.get("estado") not in PENDIENTES,
        "Aviso incompleto.",
    )
    # El aviso es informativo. Nunca liquida ni altera una venta.
    if item.aviso is not None:
        exigir(item.aviso == evento, "Se recibió un aviso contradictorio.")
        return {"recibido": True, "repetido": True}
    item.aviso = evento
    db.commit()
    return {"recibido": True, "repetido": False}


def ejecutar(db, c, clave, datos):
    exigir(clave in OPS, "Comando desconocido.")
    exigir(
        type(datos) is dict
        and not set(datos).difference(
            (
                "sesion",
                "selector",
                "folio",
                "valores",
                "confirmacion",
                "asincrono",
                "motivo",
                "escenario",
            )
        ),
        "Parámetros desconocidos.",
    )
    exigir(
        datos.get("sesion") == c.sesion,
        "Cambió el perfil. Actualiza y vuelve a revisar la selección.",
    )
    op = OPS[clave]
    folio = datos.get("folio")
    try:
        exigir(str(UUID(folio, version=4)) == folio, "Folio incorrecto.")
    except (TypeError, ValueError, AttributeError):
        raise Regla("Se requiere un folio UUID v4.") from None
    v = parametros(clave, datos.get("valores", {}))
    asincrono = datos.get("asincrono", False)
    exigir(
        type(asincrono) is bool and (not asincrono or op.numero),
        "Modo de envío no válido.",
    )
    escenario = datos.get("escenario", "normal")
    exigir(
        escenario == "normal"
        or (c.origen == "SIMULADO" and clave == "sale" and escenario in ("rechazo", "incierto")),
        "Escenario no válido.",
    )
    confirmacion = f"{c.origen} {op.numero or clave}"
    exigir(datos.get("confirmacion") == confirmacion, "Confirma el comando y el entorno.")
    callback = entorno.url_aviso(c) if asincrono else None
    exigir(not asincrono or callback, "Falta configurar la recepción de avisos en UAT.")
    if c.origen == "UAT":
        exigir(
            db.get_bind().dialect.name == "postgresql",
            "UAT requiere PostgreSQL para reservar los intentos.",
        )
    if db.get(Registro, folio):
        raise Regla("Este folio ya fue utilizado. Revisa el historial.")
    db.rollback()
    with entorno.cliente_http(c, escenario) as client:
        if clave != "version":
            entorno.login(c, client)
        try:
            ruta, query, cuerpo, esperado = reservar(
                db, c, clave, v, folio, asincrono, datos.get("motivo"), callback
            )
        except IntegrityError:
            db.rollback()
            raise Regla(
                "Folio, referencia o terminal ocupado. Consulta el historial antes de continuar."
            ) from None
        except (pagos.ProcesamientoPagoError, ReferenciaGetnetError):
            db.rollback()
            raise Regla("El intento ya se usó o no es válido para una nueva venta.") from None
        referencia = None
        lista = None
        try:
            if clave == "auth":
                resultado = {"estado": "AUTENTICADO"}
            else:
                if cuerpo is None:
                    resp = client.get(ruta, params=query, timeout=30)
                else:
                    resp = client.post(ruta, json=cuerpo)
                resp.raise_for_status()
                original = resp.json()
                referencia = recibo(original)
                if clave in CONSULTAS and not asincrono:
                    referencia = str(v["idPosTxs"])
                if clave not in CONSULTAS and isinstance(campos(original).get("data"), dict):
                    enviado = campos(campos(original)["data"]).get("customid")
                    if enviado is not None and enviado != esperado["customId"]:
                        referencia = None
                        raise Regla("Correlación incorrecta.")
                resultado = interpretar(clave, original, esperado, asincrono)
                lista = resultado.pop("_terminales", None)
                if referencia and clave not in CONSULTAS:
                    resultado.setdefault("idPosTxs", referencia)
        except (httpx.HTTPError, ValueError, TypeError, KeyError, Regla):
            resultado = {"estado": "INCIERTO" if op.numero else "ERROR_CONSULTA"}
            if referencia:
                resultado["idPosTxs"] = referencia
        try:
            salida = guardar(db, folio, resultado, referencia)
        except (SQLAlchemyError, pagos.ProcesamientoPagoError):
            db.rollback()
            raise HTTPException(
                503,
                "Resultado sin confirmar en la base. Conservar el folio y no reenviar.",
            ) from None
        if c.origen == "UAT" and clave == "sale" and salida["resultado"]["estado"] == "APROBADA_POS":
            # El SALE ya se persistió. Se consulta GET y se cierra comercialmente
            # solo si la respuesta es válida. En caso contrario queda pendiente.
            salida = confirmar_cierre(db, c, folio, cliente=client)
        if lista is not None:
            salida["terminales"] = entorno.opciones(c, lista)
        if asincrono and referencia and c.origen == "SIMULADO":
            aviso = simulador.avisos.pop(int(referencia), None)
            if aviso:
                recibir_aviso(db, aviso, c.origen)
                db.expire_all()
                salida = db.get(Registro, folio).publico()
        return salida
