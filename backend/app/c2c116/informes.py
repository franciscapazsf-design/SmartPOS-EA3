"""RF11 y RF12. Las pruebas de idempotencia y la reimpresión 109 son distintas."""

from collections import Counter

from fastapi import APIRouter, Depends
from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.evidencia_validacion import EvidenciaValidacion as E

router = APIRouter(prefix="/evidencias-validacion", tags=["EA3 - RF11 y RF12"])


@router.get("/resumen/indicadores")
def indicadores(db: Session = Depends(get_db)):
    grupos = [Counter(), Counter(), Counter()]
    filas = db.execute(
        select(E.escenario, E.resultado, E.origen, func.count(E.id)).group_by(
            E.escenario, E.resultado, E.origen
        )
    )
    for *claves, n in filas:
        for grupo, clave in zip(grupos, claves):
            grupo[clave] += n
    return dict(
        total_evidencias=sum(grupos[0].values()),
        escenarios_distintos=len(grupos[0]),
        por_escenario=grupos[0],
        por_resultado=grupos[1],
        por_origen=grupos[2],
    )


@router.get("/matriz/escenarios")
def matriz(db: Session = Depends(get_db)):
    ejecutada = and_(E.origen == "SIMULADO", E.referencia_evidencia.startswith("RF08-EJEC-"))
    filas = db.execute(
        select(E.escenario, func.count(E.id), func.sum(case((ejecutada, 1), else_=0))).group_by(
            E.escenario
        )
    )
    totales = {k: (n, m) for k, n, m in filas}
    salida = []
    for k, nombre in [
        ("coincide", "Datos coincidentes"),
        ("monto_distinto", "Monto diferente"),
        ("ticket_distinto", "Ticket diferente"),
    ]:
        n, m = totales.get(k, (0, 0))
        salida.append(
            dict(
                codigo=k,
                nombre=nombre,
                categoria="Verificación RF08",
                evidencias_registradas=n,
                ejecuciones_registradas=m,
                estado="SIMULADO" if m else "DISPONIBLE",
                entorno="SIMULACION_LOCAL",
                respaldo="Historial de evidencias",
                observacion="Solo cuentan como ejecuciones las simulaciones generadas por el backend.",
            )
        )
    salida.append(
        dict(
            codigo="duplicado",
            nombre="Prevención de un envío duplicado",
            categoria="Idempotencia",
            estado="EJECUTADO",
            entorno="PRUEBA_AUTOMATIZADA_LOCAL",
            respaldo="EA2 - TC07",
            observacion="TC07 comprueba la doble reserva. El duplicado de comprobante 109 se verifica por separado en Comandos C2C.",
            evidencias_registradas=0,
            ejecuciones_registradas=0,
        )
    )
    for k, nombre in [
        ("devolucion", "Devolución"),
        ("webhook", "Notificación asíncrona"),
    ]:
        salida.append(
            dict(
                codigo=k,
                nombre=nombre,
                categoria="Evidencias RF09",
                entorno="NO_ACREDITADO",
                estado="PENDIENTE",
                respaldo="Sin acreditación en RF09",
                observacion="Para ver las pruebas técnicas por ambiente consulta el historial de Comandos C2C.",
                evidencias_registradas=0,
                ejecuciones_registradas=0,
            )
        )
    return salida
