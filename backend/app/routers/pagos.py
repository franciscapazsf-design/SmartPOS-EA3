
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.venta import Venta
from app.models.intento_pago import IntentoPago

from app.schemas.pago import (
    IntentoPagoCrear,
    IntentoPagoRespuesta
)

from app.services.ventas_getnet import (
    preparar_venta_getnet,
    VentaGetnetError
)

from app.services.conciliacion_pago_pos import (
    conciliar_pago_pendiente_pos,
    ConciliacionPagoPOSError,
)

router = APIRouter(
    prefix="/pagos",
    tags=["Pagos"]
)


# --------------------------------------------------
# 1. CREAR INTENTO DE PAGO
# --------------------------------------------------

@router.post(
    "/intentos",
    response_model=IntentoPagoRespuesta,
    status_code=201
)
def crear_intento_pago(
    datos: IntentoPagoCrear,
    db: Session = Depends(get_db)
):
    intento_existente = db.scalar(
        select(IntentoPago).where(
            IntentoPago.clave_idempotencia ==
            datos.clave_idempotencia
        )
    )

    if intento_existente is not None:
        if intento_existente.venta_id != datos.venta_id:
            raise HTTPException(
                status_code=409,
                detail="La clave pertenece a otra venta"
            )

        return intento_existente

    try:
        venta = db.scalar(
            select(Venta)
            .where(Venta.id == datos.venta_id)
            .with_for_update()
        )

        if venta is None:
            raise HTTPException(
                status_code=404,
                detail="Venta no encontrada"
            )

        if venta.estado != "PENDIENTE":
            raise HTTPException(
                status_code=409,
                detail="La venta no está pendiente"
            )

        intento_activo = db.scalar(
            select(IntentoPago).where(
                IntentoPago.venta_id == venta.id,
                IntentoPago.estado.in_([
                    "CREADO",
                    "EN_PROCESO",
                    "VERIFICACION_PENDIENTE"
                ])
            )
        )

        if intento_activo is not None:
            raise HTTPException(
                status_code=409,
                detail=(
                    "La venta ya tiene un intento activo. "
                    "Consúltalo antes de crear otro."
                )
            )

        intento = IntentoPago(
            venta_id=venta.id,
            monto=venta.total,
            estado="CREADO",
            clave_idempotencia=datos.clave_idempotencia
        )

        db.add(intento)
        db.commit()
        db.refresh(intento)

        return intento

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError:
        db.rollback()

        existente = db.scalar(
            select(IntentoPago).where(
                IntentoPago.clave_idempotencia ==
                datos.clave_idempotencia
            )
        )

        if existente is not None:
            if existente.venta_id == datos.venta_id:
                return existente

            raise HTTPException(
                status_code=409,
                detail="La clave pertenece a otra venta"
            )

        raise HTTPException(
            status_code=409,
            detail="Conflicto al crear el intento"
        )


# --------------------------------------------------
# 2. CONSULTAR INTENTO DE PAGO
# --------------------------------------------------

@router.get(
    "/intentos/{intento_id}",
    response_model=IntentoPagoRespuesta
)
def obtener_intento_pago(
    intento_id: int,
    db: Session = Depends(get_db)
):
    intento = db.get(IntentoPago, intento_id)

    if intento is None:
        raise HTTPException(
            status_code=404,
            detail="Intento de pago no encontrado"
        )

    return intento


# --------------------------------------------------
# 3. LISTAR INTENTOS DE UNA VENTA
# --------------------------------------------------

@router.get(
    "/ventas/{venta_id}/intentos",
    response_model=list[IntentoPagoRespuesta]
)
def listar_intentos_venta(
    venta_id: int,
    db: Session = Depends(get_db)
):
    venta = db.get(Venta, venta_id)

    if venta is None:
        raise HTTPException(
            status_code=404,
            detail="Venta no encontrada"
        )

    return db.scalars(
        select(IntentoPago)
        .where(IntentoPago.venta_id == venta_id)
        .order_by(IntentoPago.id.desc())
    ).all()


# --------------------------------------------------
# 4. PREPARAR PAGO GETNET (SIN ENVIAR COBRO)
# --------------------------------------------------

@router.post(
    "/intentos/{intento_id}/preparar-getnet"
)
def preparar_pago_getnet(
    intento_id: int,
    db: Session = Depends(get_db)
):
    intento = db.get(IntentoPago, intento_id)

    if intento is None:
        raise HTTPException(
            status_code=404,
            detail="Intento de pago no encontrado"
        )

    venta = db.get(Venta, intento.venta_id)

    if venta is None:
        raise HTTPException(
            status_code=404,
            detail="Venta asociada no encontrada"
        )

    if venta.estado != "PENDIENTE":
        raise HTTPException(
            status_code=409,
            detail="La venta no está pendiente"
        )

    if intento.estado != "CREADO":
        raise HTTPException(
            status_code=409,
            detail="El intento no está en estado CREADO"
        )

    if intento.monto != venta.total:
        raise HTTPException(
            status_code=409,
            detail="El monto no coincide con la venta"
        )

    try:
        solicitud = preparar_venta_getnet(
            monto=intento.monto,
            numero_ticket=(
                f"SMARTPOS-{venta.id}-{intento.id}"
            ),
            numero_venta=venta.id,
            numero_intento=intento.id
        )

    except VentaGetnetError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        ) from error

    return {
        "mensaje": (
            "Solicitud Getnet preparada correctamente"
        ),
        "modo": "SIMULACION_LOCAL",
        "enviado_getnet": False,
        "venta_id": venta.id,
        "intento_id": intento.id,
        "monto": solicitud["amount"],
        "ticket": solicitud["ticketNumber"],
        "custom_id": solicitud["customId"],
        "comando": solicitud["command"],
        "estado_venta": venta.estado,
        "estado_intento": intento.estado
    }


# --------------------------------------------------
# 5. CONCILIACION PRELIMINAR POS
# --------------------------------------------------

@router.post(
    "/intentos/{intento_id}/conciliar-pos"
)
def conciliar_intento_pago_pos(
    intento_id: int,
    db: Session = Depends(get_db),
):
    """
    Consulta una transaccion Getnet ya registrada
    mediante GET_TRANSACTION (comando 99).

    No envia SALE.
    No modifica el estado de la venta.
    No confirma pagos automaticamente.
    """

    if intento_id <= 0:
        raise HTTPException(
            status_code=422,
            detail="Identificador de intento no valido",
        )

    try:
        resultado = conciliar_pago_pendiente_pos(
            db=db,
            intento_id=intento_id,
        )

    except ConciliacionPagoPOSError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error

    return {
        "mensaje": "Conciliacion preliminar completada",
        "resultado": resultado,
        "pago_aprobado": False,
        "puede_marcar_venta_pagada": False,
    }


# --------------------------------------------------
# 6. CONCILIACION PRELIMINAR GETNET CLOUD
# --------------------------------------------------

from app.services.conciliacion_pago_cloud import (
    conciliar_pago_pendiente_cloud,
    ConciliacionPagoCloudError,
)


@router.post(
    "/intentos/{intento_id}/conciliar-cloud"
)
def conciliar_intento_pago_cloud(
    intento_id: int,
    db: Session = Depends(get_db),
):
    """
    Consulta el estado de una transaccion en Getnet Cloud.

    No envia SALE.
    No modifica PostgreSQL.
    No marca ventas como pagadas.
    No autoriza reenvios automaticos.
    """

    if intento_id <= 0:
        raise HTTPException(
            status_code=422,
            detail="Identificador de intento no valido",
        )

    try:
        resultado = conciliar_pago_pendiente_cloud(
            db=db,
            intento_id=intento_id,
        )

    except ConciliacionPagoCloudError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error

    return {
        "mensaje": "Consulta Cloud completada",
        "resultado": resultado,
        "pago_aprobado": False,
        "puede_marcar_venta_pagada": False,
    }
