
from sqlalchemy import Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DetalleVenta(Base):
    __tablename__ = "detalle_ventas"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    venta_id: Mapped[int] = mapped_column(
        ForeignKey("ventas.id"),
        nullable=False,
        index=True
    )

    producto_id: Mapped[int] = mapped_column(
        ForeignKey("productos.id"),
        nullable=False
    )

    cantidad: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    precio_unitario: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    subtotal: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
