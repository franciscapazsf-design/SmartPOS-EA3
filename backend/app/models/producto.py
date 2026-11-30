
from sqlalchemy import Integer, String, Boolean
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Producto(Base):
    __tablename__ = "productos"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    sku: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False
    )

    nombre: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    precio: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    stock_actual: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )

    stock_minimo: Mapped[int] = mapped_column(
        Integer,
        default=5,
        nullable=False
    )

    activo: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )
