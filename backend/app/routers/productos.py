from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.producto import Producto
from app.schemas.producto import (
    ProductoCrear,
    ProductoEditar,
    ProductoRespuesta,
)

router = APIRouter(
    prefix="/productos",
    tags=["Productos"]
)


@router.post(
    "/",
    response_model=ProductoRespuesta,
    status_code=201
)
def crear_producto(
    datos: ProductoCrear,
    db: Session = Depends(get_db)
):
    producto = Producto(**datos.model_dump())
    db.add(producto)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="No se pudo registrar: SKU duplicado o datos invalidos"
        )

    db.refresh(producto)
    return producto


@router.get(
    "/",
    response_model=list[ProductoRespuesta]
)
def listar_productos(
    db: Session = Depends(get_db)
):
    return db.scalars(
        select(Producto).order_by(Producto.id)
    ).all()


@router.get(
    "/{producto_id}",
    response_model=ProductoRespuesta
)
def obtener_producto(
    producto_id: int,
    db: Session = Depends(get_db)
):
    producto = db.get(Producto, producto_id)

    if producto is None:
        raise HTTPException(
            status_code=404,
            detail="Producto no encontrado"
        )

    return producto


@router.put(
    "/{producto_id}",
    response_model=ProductoRespuesta
)
def editar_producto(
    producto_id: int,
    datos: ProductoEditar,
    db: Session = Depends(get_db)
):
    producto = db.get(Producto, producto_id)

    if producto is None:
        raise HTTPException(
            status_code=404,
            detail="Producto no encontrado"
        )

    producto.nombre = datos.nombre
    producto.precio = datos.precio
    producto.stock_minimo = datos.stock_minimo

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="No se pudo actualizar el producto"
        )

    db.refresh(producto)
    return producto
