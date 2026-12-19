
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.producto import Producto
from app.models.movimiento_inventario import MovimientoInventario
from app.schemas.inventario import (
    MovimientoCrear,
    MovimientoRespuesta
)

router = APIRouter(
    prefix="/inventario",
    tags=["Inventario"]
)


@router.post(
    "/movimientos",
    response_model=MovimientoRespuesta,
    status_code=201
)
def registrar_movimiento(
    datos: MovimientoCrear,
    db: Session = Depends(get_db)
):
    try:
        # Bloquear el producto durante la operación.
        # PostgreSQL impide que dos movimientos
        # modifiquen simultáneamente el mismo stock.
        producto = db.scalar(
            select(Producto)
            .where(Producto.id == datos.producto_id)
            .with_for_update()
        )

        if producto is None or not producto.activo:
            raise HTTPException(
                status_code=404,
                detail="Producto no encontrado o inactivo"
            )

        stock_anterior = producto.stock_actual

        if datos.tipo == "ENTRADA":
            stock_nuevo = stock_anterior + datos.cantidad

        else:
            if datos.cantidad > stock_anterior:
                raise HTTPException(
                    status_code=400,
                    detail="Stock insuficiente para realizar la salida"
                )

            stock_nuevo = stock_anterior - datos.cantidad

        producto.stock_actual = stock_nuevo

        movimiento = MovimientoInventario(
            producto_id=datos.producto_id,
            tipo=datos.tipo,
            cantidad=datos.cantidad,
            stock_anterior=stock_anterior,
            stock_nuevo=stock_nuevo,
            motivo=datos.motivo
        )

        db.add(movimiento)

        # El cambio de stock y el movimiento
        # se confirman juntos.
        db.commit()
        db.refresh(movimiento)

        return movimiento

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible registrar el movimiento"
        )


@router.get(
    "/movimientos",
    response_model=list[MovimientoRespuesta]
)
def listar_movimientos(
    db: Session = Depends(get_db)
):
    return db.scalars(
        select(MovimientoInventario)
        .order_by(MovimientoInventario.id.desc())
    ).all()


@router.get("/alertas")
def obtener_alertas_stock(
    db: Session = Depends(get_db)
):
    productos = db.scalars(
        select(Producto)
        .where(
            Producto.activo.is_(True),
            Producto.stock_actual <= Producto.stock_minimo
        )
        .order_by(Producto.stock_actual.asc())
    ).all()

    alertas = []

    for producto in productos:
        alertas.append({
            "producto_id": producto.id,
            "sku": producto.sku,
            "nombre": producto.nombre,
            "stock_actual": producto.stock_actual,
            "stock_minimo": producto.stock_minimo,
            "estado": (
                "SIN_STOCK"
                if producto.stock_actual == 0
                else "STOCK_BAJO"
            )
        })

    return {
        "total_alertas": len(alertas),
        "productos": alertas
    }
