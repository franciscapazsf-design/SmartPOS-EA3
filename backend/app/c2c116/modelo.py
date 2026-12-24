from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, Column, DateTime, Integer, String

from app.database import Base


class Registro(Base):
    __tablename__ = "c2c_operaciones"
    folio = Column(String(36), primary_key=True)
    origen = Column(String(12), nullable=False)
    pos = Column(String(64), nullable=False, index=True)
    clave = Column(String(32), nullable=False)
    fecha = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    intento_id = Column(Integer)
    motivo = Column(String(60))
    correlacion = Column(String(25), nullable=False, unique=True)
    ocupacion = Column(String(64), unique=True)
    negocio = Column(String(64), unique=True)
    asincrono = Column(Boolean, nullable=False)
    referencia = Column(String(40), index=True)
    estado = Column(String(45), nullable=False)
    esperado = Column(JSON, nullable=False)
    resumen = Column(JSON, nullable=False)
    aviso = Column(JSON, nullable=True)

    def publico(self):
        # SQLite devuelve fechas sin zona. Todos los registros se generan en UTC.
        fecha = self.fecha if self.fecha.tzinfo else self.fecha.replace(tzinfo=timezone.utc)
        return dict(
            folio=self.folio,
            origen=self.origen,
            fecha=fecha.astimezone(timezone.utc).isoformat(),
            monto_solicitado=self.esperado.get("montoSolicitado"),
            operacion_solicitada=self.esperado.get("operationId"),
            consulta_solicitada=self.esperado.get("idPosTxs"),
            clave=self.clave,
            intento=self.intento_id,
            motivo=self.motivo,
            ticket=self.esperado.get("ticketNumber"),
            asincrono=self.asincrono,
            resultado=self.resumen,
            aviso=self.aviso,
        )
