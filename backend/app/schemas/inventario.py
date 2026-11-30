
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class MovimientoCrear(BaseModel):
    producto_id: int = Field(gt=0)
    tipo: Literal["ENTRADA", "SALIDA"]
    cantidad: int = Field(gt=0)
    motivo: str = Field(min_length=1, max_length=250)


class MovimientoRespuesta(MovimientoCrear):
    id: int
    stock_anterior: int
    stock_nuevo: int
    fecha: datetime

    model_config = ConfigDict(from_attributes=True)
