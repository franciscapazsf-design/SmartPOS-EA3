
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.intento_pago import IntentoPago
from app.models.evidencia_validacion import EvidenciaValidacion


from uuid import uuid4

from app.routers.simulacion_rf08 import (
    simular_verificacion_rf08,
)


router = APIRouter(
    prefix="/evidencias-validacion",
    tags=["EA3 - RF09 y RF10 - Evidencias"]
)


EscenarioRF08 = Literal[
    "coincide",
    "monto_distinto",
    "ticket_distinto",
]

ResultadoSimulado = Literal[
    "COINCIDENCIA_SIMULADA",
    "INCONSISTENCIA_SIMULADA",
]

RESULTADOS_ESPERADOS = {
    "coincide": "COINCIDENCIA_SIMULADA",
    "monto_distinto": "INCONSISTENCIA_SIMULADA",
    "ticket_distinto": "INCONSISTENCIA_SIMULADA",
}


class EvidenciaCrear(BaseModel):
    intento_id: int = Field(gt=0)
    escenario: EscenarioRF08
    resultado: ResultadoSimulado
    origen: Literal["SIMULADO"]
    observaciones: str | None = Field(
        default=None, max_length=1000
    )
    referencia_evidencia: str = Field(
        min_length=1, max_length=255
    )


class EvidenciaRespuesta(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    intento_id: int
    escenario: str
    resultado: str
    origen: str
    observaciones: str | None
    referencia_evidencia: str
    fecha_creacion: datetime


@router.post(
    "",
    response_model=EvidenciaRespuesta,
    status_code=201,
)
def registrar_evidencia(
    datos: EvidenciaCrear,
    db: Session = Depends(get_db),
):
    intento = db.get(IntentoPago, datos.intento_id)

    if intento is None:
        raise HTTPException(
            status_code=404,
            detail="Intento de pago no encontrado",
        )

    if datos.resultado != RESULTADOS_ESPERADOS[datos.escenario]:
        raise HTTPException(
            status_code=422,
            detail="Resultado incompatible con el escenario",
        )

    referencia = datos.referencia_evidencia.strip()


    if referencia.upper().startswith("RF08-EJEC-"):
        raise HTTPException(
            status_code=422,
            detail="Referencia reservada para ejecuciones RF08",
        )


    if not referencia:
        raise HTTPException(
            status_code=422,
            detail="La referencia de evidencia es obligatoria",
        )

    evidencia = EvidenciaValidacion(
        intento_id=intento.id,
        escenario=datos.escenario,
        resultado=datos.resultado,
        origen="SIMULADO",
        observaciones=datos.observaciones,
        referencia_evidencia=referencia,
    )

    try:
        db.add(evidencia)
        db.commit()
        db.refresh(evidencia)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible registrar la evidencia",
        )

    return evidencia


@router.get(
    "",
    response_model=list[EvidenciaRespuesta],
)
def listar_evidencias(
    intento_id: int | None = Query(default=None, gt=0),
    escenario: EscenarioRF08 | None = None,
    resultado: ResultadoSimulado | None = None,
    origen: Literal["SIMULADO", "UAT"] | None = None,
    limite: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    consulta = select(EvidenciaValidacion)

    if intento_id is not None:
        consulta = consulta.where(
            EvidenciaValidacion.intento_id == intento_id
        )

    if escenario is not None:
        consulta = consulta.where(
            EvidenciaValidacion.escenario == escenario
        )

    if resultado is not None:
        consulta = consulta.where(
            EvidenciaValidacion.resultado == resultado
        )

    if origen is not None:
        consulta = consulta.where(
            EvidenciaValidacion.origen == origen
        )

    consulta = (
        consulta
        .order_by(
            EvidenciaValidacion.fecha_creacion.desc(),
            EvidenciaValidacion.id.desc(),
        )
        .limit(limite)
    )

    return db.scalars(consulta).all()


@router.get(
    "/{evidencia_id}",
    response_model=EvidenciaRespuesta,
)
def consultar_evidencia(
    evidencia_id: int,
    db: Session = Depends(get_db),
):
    evidencia = db.get(EvidenciaValidacion, evidencia_id)

    if evidencia is None:
        raise HTTPException(
            status_code=404,
            detail="Evidencia no encontrada",
        )

    return evidencia


class EvidenciaSimulacionCrear(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    intento_id: int = Field(gt=0)

    escenario: EscenarioRF08

    motivo: str = Field(
        min_length=1,
        max_length=250,
    )

    observaciones: str | None = Field(
        default=None,
        max_length=500,
    )


@router.post(
    "/simulacion-rf08",
    response_model=EvidenciaRespuesta,
    status_code=201,
)
def ejecutar_y_registrar_rf08(
    datos: EvidenciaSimulacionCrear,
    db: Session = Depends(get_db),
):

    # Reutilizar la simulacion implementada en EA2.
    resultado = simular_verificacion_rf08(
        intento_id=datos.intento_id,
        escenario=datos.escenario,
        db=db,
    )

    # Controles adicionales de seguridad.
    if (
        resultado["modo"] != "SIMULACION_LOCAL"
        or resultado["pago_aprobado"] is not False
        or resultado["puede_marcar_venta_pagada"] is not False
    ):
        raise HTTPException(
            status_code=500,
            detail="Resultado de simulacion inesperado",
        )

    validaciones = resultado["validaciones"]

    resumen = (
        f"Motivo: {datos.motivo}. "
        f"Identidad coincide: "
        f"{validaciones['identidad_validada']}. "
        f"Monto coincide: "
        f"{validaciones['monto_validado']}. "
        f"Ticket coincide: "
        f"{validaciones['ticket_validado']}. "
        "Sin aprobacion financiera."
    )

    if datos.observaciones:
        resumen += (
            f" Observaciones: {datos.observaciones}"
        )

    evidencia = EvidenciaValidacion(
        intento_id=datos.intento_id,
        escenario=resultado["escenario"],
        resultado=resultado["resultado_simulacion"],
        origen="SIMULADO",
        observaciones=resumen,
        referencia_evidencia=(
            "RF08-EJEC-" + uuid4().hex
        ),
    )

    try:
        db.add(evidencia)
        db.flush()
        db.refresh(evidencia)

        respuesta = EvidenciaRespuesta.model_validate(
            evidencia
        )

        db.commit()

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="No fue posible registrar la simulacion",
        )

    return respuesta
