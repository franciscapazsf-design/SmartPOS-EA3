from pydantic import BaseModel, ConfigDict, Field


class ProductoCrear(BaseModel):
    sku: str = Field(min_length=1, max_length=50)
    nombre: str = Field(min_length=1, max_length=150)
    precio: int = Field(gt=0)
    stock_actual: int = Field(ge=0)
    stock_minimo: int = Field(default=5, ge=0)


class ProductoEditar(BaseModel):
    nombre: str = Field(min_length=1, max_length=150)
    precio: int = Field(gt=0)
    stock_minimo: int = Field(ge=0)


class ProductoRespuesta(ProductoCrear):
    id: int
    activo: bool

    model_config = ConfigDict(from_attributes=True)
