from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.venta import Venta
from app.models.intento_pago import IntentoPago


router = APIRouter(prefix="/pagos", tags=["RF08 - Simulacion"])


@router.get("/intentos/{intento_id}/simulacion-rf08")
def simular_verificacion_rf08(
    intento_id: int,
    escenario: Literal[
        "coincide",
        "monto_distinto",
        "ticket_distinto"
    ] = "coincide",
    db: Session = Depends(get_db),
):
    # Exclusivamente demostracion. No llama a Getnet.
    if intento_id <= 0:
        raise HTTPException(
            status_code=422,
            detail="Identificador invalido"
        )

    intento = db.get(IntentoPago, intento_id)

    if intento is None:
        raise HTTPException(
            status_code=404,
            detail="Intento no encontrado"
        )

    venta = db.get(Venta, intento.venta_id)

    if venta is None:
        raise HTTPException(
            status_code=404,
            detail="Venta no encontrada"
        )

    if (
        venta.estado != "PENDIENTE"
        or intento.estado != "VERIFICACION_PENDIENTE"
    ):
        raise HTTPException(
            status_code=409,
            detail="La operacion no esta pendiente de verificacion"
        )

    # Datos esperados tomados de PostgreSQL.
    id_esperado = intento.id_transaccion_getnet
    monto_esperado = intento.monto
    ticket_esperado = intento.ticket_number

    if (
        not isinstance(id_esperado, str)
        or not id_esperado.isascii()
        or not id_esperado.isdecimal()
        or int(id_esperado) <= 0
        or type(monto_esperado) is not int
        or monto_esperado <= 0
        or venta.total != monto_esperado
    ):
        raise HTTPException(
            status_code=409,
            detail="Los datos persistidos no permiten la simulacion"
        )

    # Respuesta ficticia construida para la demostracion.
    id_simulado = id_esperado
    monto_simulado = monto_esperado
    ticket_simulado = ticket_esperado

    if escenario == "monto_distinto":
        monto_simulado += 1

    if escenario == "ticket_distinto":
        ticket_simulado = "TICKET-FICTICIO-DIFERENTE"

    identidad_valida = id_simulado == id_esperado
    monto_valido = monto_simulado == monto_esperado
    ticket_valido = (
        isinstance(ticket_esperado, str)
        and bool(ticket_esperado.strip())
        and ticket_simulado == ticket_esperado
    )

    coincide = (
        identidad_valida
        and monto_valido
        and ticket_valido
    )

    return {
        "modo": "SIMULACION_LOCAL",
        "escenario": escenario,
        "intento_id": intento.id,
        "venta_id": venta.id,
        "datos_esperados": {
            "id_getnet": id_esperado,
            "monto": monto_esperado,
            "ticket": ticket_esperado,
        },
        "respuesta_ficticia": {
            "id_getnet": id_simulado,
            "monto": monto_simulado,
            "ticket": ticket_simulado,
        },
        "validaciones": {
            "identidad_validada": identidad_valida,
            "monto_validado": monto_valido,
            "ticket_validado": ticket_valido,
        },
        "resultado_simulacion": (
            "COINCIDENCIA_SIMULADA"
            if coincide else "INCONSISTENCIA_SIMULADA"
        ),
        "pago_aprobado": False,
        "puede_marcar_venta_pagada": False,
        "estado_venta": venta.estado,
        "estado_intento": intento.estado,
        "mensaje": (
            "Datos ficticios. No se consulto Getnet, "
            "no se realizo SALE y no se modifico PostgreSQL."
        ),
    }
