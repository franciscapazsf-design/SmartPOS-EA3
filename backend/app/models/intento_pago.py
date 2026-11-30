
from datetime import datetime, timezone

from sqlalchemy import (
    Integer,
    String,
    DateTime,
    ForeignKey,
    UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class IntentoPago(Base):
    __tablename__ = "intentos_pago"

    __table_args__ = (
        UniqueConstraint(
            "clave_idempotencia",
            name="uq_intento_pago_idempotencia"
        ),
        UniqueConstraint(
            "id_transaccion_getnet",
            name="uq_intento_pago_transaccion_getnet"
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    venta_id: Mapped[int] = mapped_column(
        ForeignKey("ventas.id"),
        nullable=False,
        index=True
    )

    monto: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    estado: Mapped[str] = mapped_column(
        String(30),
        default="CREADO",
        nullable=False
    )

    clave_idempotencia: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    id_transaccion_getnet: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True
    )

    # Ticket utilizado para identificar
    # la operación SALE enviada a Getnet.
    ticket_number: Mapped[str | None] = mapped_column(
        String(24),
        nullable=True
    )

    # Fecha en que se registra el inicio
    # del envío hacia Getnet.
    fecha_inicio_envio: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    # Descripción breve para seguimiento
    # y conciliación de la operación.
    detalle_estado: Mapped[str | None] = mapped_column(
        String(250),
        nullable=True
    )

    fecha_creacion: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    fecha_actualizacion: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )
