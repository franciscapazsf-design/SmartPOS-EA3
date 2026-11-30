
from datetime import datetime

from pydantic import BaseModel, Field


class ItemVentaCrear(BaseModel):
    producto_id: int = Field(gt=0)
    cantidad: int = Field(gt=0)


class VentaCrear(BaseModel):
    items: list[ItemVentaCrear] = Field(min_length=1)


class DetalleVentaRespuesta(BaseModel):
    producto_id: int
    cantidad: int
    precio_unitario: int
    subtotal: int


class VentaRespuesta(BaseModel):
    id: int
    total: int
    estado: str
    fecha: datetime
    detalles: list[DetalleVentaRespuesta]
