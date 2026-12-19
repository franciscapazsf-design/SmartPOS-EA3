
from datetime import datetime, timezone



from sqlalchemy import (
    Integer,
    String,
    DateTime,
    ForeignKey,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class EvidenciaValidacion(Base):
    __tablename__ = "evidencias_validacion"

    __table_args__ = (
        CheckConstraint(
            "origen IN ('UAT', 'SIMULADO')",
            name="ck_evidencia_origen",
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    intento_id: Mapped[int] = mapped_column(
        ForeignKey("intentos_pago.id"),
        nullable=False,
        index=True,
    )

    escenario: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    resultado: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    origen: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    observaciones: Mapped[str | None] = mapped_column(
        String(1000),
        nullable=True,
    )

    referencia_evidencia: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    fecha_creacion: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
