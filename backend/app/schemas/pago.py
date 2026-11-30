
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class IntentoPagoCrear(BaseModel):
    venta_id: int = Field(gt=0)
    clave_idempotencia: str = Field(
        min_length=8,
        max_length=100
    )


class IntentoPagoRespuesta(BaseModel):
    id: int
    venta_id: int
    monto: int
    estado: str
    clave_idempotencia: str
    id_transaccion_getnet: str | None
    fecha_creacion: datetime
    fecha_actualizacion: datetime

    model_config = ConfigDict(from_attributes=True)
