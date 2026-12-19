
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.producto import Producto
from app.models.venta import Venta
from app.models.detalle_venta import DetalleVenta
from app.schemas.venta import VentaCrear, VentaRespuesta

router = APIRouter(
    prefix="/ventas",
    tags=["Ventas"]
)


@router.post(
    "/",
    response_model=VentaRespuesta,
    status_code=201
)
def crear_venta(
    datos: VentaCrear,
    db: Session = Depends(get_db)
):
    try:
        # Evitar el mismo producto repetido
        ids = [item.producto_id for item in datos.items]

        if len(ids) != len(set(ids)):
            raise HTTPException(
                status_code=400,
                detail="Un producto no puede repetirse en el carrito"
            )

        detalles = []
        total = 0

        for item in datos.items:
            producto = db.scalar(
                select(Producto).where(
                    Producto.id == item.producto_id,
                    Producto.activo.is_(True)
                )
            )

            if producto is None:
                raise HTTPException(
                    status_code=404,
                    detail=f"Producto {item.producto_id} no encontrado"
                )

            if producto.stock_actual < item.cantidad:
                raise HTTPException(
                    status_code=400,
                    detail=f"Stock insuficiente para {producto.nombre}"
                )

            subtotal = producto.precio * item.cantidad
            total += subtotal

            detalles.append({
                "producto_id": producto.id,
                "cantidad": item.cantidad,
                "precio_unitario": producto.precio,
                "subtotal": subtotal
            })

        venta = Venta(
            total=total,
            estado="PENDIENTE"
        )

        db.add(venta)
        db.flush()

        for detalle in detalles:
            db.add(
                DetalleVenta(
                    venta_id=venta.id,
                    **detalle
                )
            )

        db.commit()
        db.refresh(venta)

        return {
            "id": venta.id,
            "total": venta.total,
            "estado": venta.estado,
            "fecha": venta.fecha,
            "detalles": detalles
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="No fue posible crear la venta"
        )


@router.get("/")
def listar_ventas(
    db: Session = Depends(get_db)
):
    ventas = db.scalars(
        select(Venta).order_by(Venta.id.desc())
    ).all()

    return [
        {
            "id": venta.id,
            "total": venta.total,
            "estado": venta.estado,
            "fecha": venta.fecha
        }
        for venta in ventas
    ]


@router.get(
    "/{venta_id}",
    response_model=VentaRespuesta
)
def obtener_venta(
    venta_id: int,
    db: Session = Depends(get_db)
):
    venta = db.get(Venta, venta_id)

    if venta is None:
        raise HTTPException(
            status_code=404,
            detail="Venta no encontrada"
        )

    detalles = db.scalars(
        select(DetalleVenta)
        .where(DetalleVenta.venta_id == venta_id)
        .order_by(DetalleVenta.id)
    ).all()

    return {
        "id": venta.id,
        "total": venta.total,
        "estado": venta.estado,
        "fecha": venta.fecha,
        "detalles": [
            {
                "producto_id": detalle.producto_id,
                "cantidad": detalle.cantidad,
                "precio_unitario": detalle.precio_unitario,
                "subtotal": detalle.subtotal
            }
            for detalle in detalles
        ]
    }
