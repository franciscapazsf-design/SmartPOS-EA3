from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from app.models.intento_pago import IntentoPago
from app.models.venta import Venta
from app.routers.simulacion_rf08 import simular_verificacion_rf08


def preparar_db():
    intento = SimpleNamespace(
        id=3,
        venta_id=5,
        monto=1000,
        estado="VERIFICACION_PENDIENTE",
        id_transaccion_getnet="972915",
        ticket_number="SMARTPOS-5-3",
    )

    venta = SimpleNamespace(
        id=5,
        total=1000,
        estado="PENDIENTE",
    )

    db = Mock()

    def obtener(modelo, identificador):
        if modelo is IntentoPago:
            return intento
        if modelo is Venta:
            return venta
        raise AssertionError("Modelo inesperado")

    db.get.side_effect = obtener
    return db


@pytest.mark.parametrize(
    "escenario,monto_valido,ticket_valido,resultado",
    [
        ("coincide", True, True, "COINCIDENCIA_SIMULADA"),
        (
            "monto_distinto",
            False,
            True,
            "INCONSISTENCIA_SIMULADA",
        ),
        (
            "ticket_distinto",
            True,
            False,
            "INCONSISTENCIA_SIMULADA",
        ),
    ],
)
def test_escenarios_rf08(
    escenario,
    monto_valido,
    ticket_valido,
    resultado,
):
    db = preparar_db()

    respuesta = simular_verificacion_rf08(
        intento_id=3,
        escenario=escenario,
        db=db,
    )

    assert respuesta["modo"] == "SIMULACION_LOCAL"
    assert respuesta["resultado_simulacion"] == resultado
    assert respuesta["validaciones"]["identidad_validada"] is True
    assert respuesta["validaciones"]["monto_validado"] is monto_valido
    assert respuesta["validaciones"]["ticket_validado"] is ticket_valido
    assert respuesta["pago_aprobado"] is False
    assert respuesta["puede_marcar_venta_pagada"] is False

    db.commit.assert_not_called()
    db.flush.assert_not_called()
    db.add.assert_not_called()
    db.delete.assert_not_called()


def test_no_simular_intento_creado():
    db = preparar_db()
    intento = db.get(IntentoPago, 3)
    intento.estado = "CREADO"

    with pytest.raises(HTTPException) as error:
        simular_verificacion_rf08(
            intento_id=3,
            escenario="coincide",
            db=db,
        )

    assert error.value.status_code == 409


def test_intento_no_encontrado():
    db = preparar_db()
    db.get.return_value = None
    db.get.side_effect = None

    with pytest.raises(HTTPException) as error:
        simular_verificacion_rf08(
            intento_id=999,
            escenario="coincide",
            db=db,
        )

    assert error.value.status_code == 404
