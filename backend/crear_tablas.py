
from app.database import Base, engine

from app.models.producto import Producto
from app.models.movimiento_inventario import MovimientoInventario
from app.models.venta import Venta
from app.models.detalle_venta import DetalleVenta
from app.models.intento_pago import IntentoPago

print("Verificando tablas de SmartPOS...")

Base.metadata.create_all(bind=engine)

print("¡Tablas verificadas y creadas correctamente!")
