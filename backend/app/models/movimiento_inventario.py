from datetime import datetime, timezone

from sqlalchemy import (
    Integer,
    String,
    DateTime,
    ForeignKey,
    Index,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class MovimientoInventario(Base):
    __tablename__ = "movimientos_inventario"
    __table_args__ = (
        Index(
            "uq_mov_inv_salida_venta_producto",
            "venta_id",
            "producto_id",
            unique=True,
            postgresql_where=text(
                "venta_id IS NOT NULL AND tipo = 'SALIDA'"
            ),
        ),
    )
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    producto_id: Mapped[int] = mapped_column(
        ForeignKey("productos.id"),
        nullable=False,
        index=True
    )

    tipo: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    cantidad: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    stock_anterior: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    stock_nuevo: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    motivo: Mapped[str] = mapped_column(
        String(250),
        nullable=False
    )

    fecha: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    venta_id: Mapped[int | None] = mapped_column(
        ForeignKey("ventas.id"),
        nullable=True,
        index=True
    )
