
"""
Cierre transaccional de ventas SmartPOS.

No envía solicitudes SALE.
Consulta una transacción existente en Getnet Cloud.
Actualiza venta, intento e inventario de forma atómica.

No ejecutar contra ventas reales sin completar
las pruebas y autorizar expresamente el cierre.
"""

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.venta import Venta
from app.models.intento_pago import IntentoPago
from app.models.detalle_venta import DetalleVenta
from app.models.producto import Producto
from app.models.movimiento_inventario import MovimientoInventario

from app.services.conciliacion_pago_cloud import (
    conciliar_pago_pendiente_cloud,
    ConciliacionPagoCloudError,
)


class CierreVentaError(Exception):
    pass


def cerrar_venta_pagada(
    db: Session,
    intento_id: int,
    *,
    consultar=None,
):
    """
    Confirma comercialmente una venta aprobada.

    Consulta Getnet mediante GET, nunca SALE.

    Realiza un único commit para:
    - Actualizar venta.
    - Actualizar intento.
    - Descontar inventario.
    - Registrar movimientos de salida.

    Si ocurre un error antes del commit,
    revierte los cambios de PostgreSQL.
    """

    if type(intento_id) is not int or intento_id <= 0:
        raise CierreVentaError(
            "Identificador de intento no válido"
        )

    try:
        # ------------------------------------------
        # 1. CONSULTAR Y VALIDAR GETNET CLOUD
        # ------------------------------------------
        # Esta función no realiza cobros ni
        # modifica los registros comerciales.

        try:
            # El panel C2C aporta una consulta interna usando el perfil UAT activo.
            # Las llamadas anteriores conservan su conciliador habitual.
            conciliacion = (consultar or conciliar_pago_pendiente_cloud)(
                db=db,
                intento_id=intento_id,
            )
        except ConciliacionPagoCloudError as error:
            raise CierreVentaError(
                f"No fue posible validar el pago: {error}"
            ) from error

        if (
            conciliacion.get("estado_consulta")
            != "FINALIZADA"
            or conciliacion.get("resultado_pos")
            != "APROBADO"
            or conciliacion.get("response_code") != 0
            or conciliacion.get(
                "resultado_pos_aprobatorio"
            ) is not True
            or conciliacion.get(
                "identidad_consulta_vinculada"
            ) is not True
            or conciliacion.get(
                "monto_validado"
            ) is not True
            or conciliacion.get(
                "ticket_validado"
            ) is not True
        ):
            raise CierreVentaError(
                "Getnet no entregó una aprobación "
                "completamente validada"
            )

        # ------------------------------------------
        # 2. RECUPERAR REFERENCIA DEL INTENTO
        # ------------------------------------------

        referencia = db.get(
            IntentoPago,
            intento_id,
        )

        if referencia is None:
            raise CierreVentaError(
                "Intento de pago no encontrado"
            )

        venta_id = referencia.venta_id

        # ------------------------------------------
        # 3. BLOQUEAR VENTA
        # ------------------------------------------

        venta = db.scalar(
            select(Venta)
            .where(Venta.id == venta_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        if venta is None:
            raise CierreVentaError(
                "Venta asociada no encontrada"
            )

        if venta.estado != "PENDIENTE":
            raise CierreVentaError(
                "La venta ya no está pendiente. "
                "No se realizará otro descuento."
            )

        # ------------------------------------------
        # 4. BLOQUEAR INTENTO
        # ------------------------------------------

        intento = db.scalar(
            select(IntentoPago)
            .where(IntentoPago.id == intento_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        if intento is None:
            raise CierreVentaError(
                "Intento de pago no encontrado"
            )

        if intento.venta_id != venta.id:
            raise CierreVentaError(
                "El intento no pertenece a la venta"
            )

        if intento.estado != "VERIFICACION_PENDIENTE":
            raise CierreVentaError(
                "El intento ya no permite "
                "confirmación comercial"
            )

        if (
            type(venta.total) is not int
            or venta.total <= 0
            or type(intento.monto) is not int
            or intento.monto != venta.total
        ):
            raise CierreVentaError(
                "El monto del intento no coincide "
                "con el total de la venta"
            )

        if (
            conciliacion.get("venta_id") != venta.id
            or conciliacion.get("intento_id") != intento.id
            or conciliacion.get("id_pos_txs")
            != intento.id_transaccion_getnet
        ):
            raise CierreVentaError(
                "Los identificadores conciliados "
                "no coinciden con PostgreSQL"
            )

        if (
            ("ticket_conciliado" in conciliacion and conciliacion["ticket_conciliado"] != intento.ticket_number)
            or ("monto_conciliado" in conciliacion and conciliacion["monto_conciliado"] != intento.monto)
        ):
            raise CierreVentaError("El ticket o monto cambió después de la consulta")

        # ------------------------------------------
        # 5. OBTENER DETALLES DE LA VENTA
        # ------------------------------------------

        detalles = db.scalars(
            select(DetalleVenta)
            .where(DetalleVenta.venta_id == venta.id)
            .order_by(DetalleVenta.id)
            .with_for_update()
        ).all()

        if not detalles:
            raise CierreVentaError(
                "La venta no contiene productos"
            )

        cantidades = defaultdict(int)
        total_calculado = 0

        for detalle in detalles:
            if (
                type(detalle.producto_id) is not int
                or type(detalle.cantidad) is not int
                or detalle.cantidad <= 0
                or type(detalle.precio_unitario) is not int
                or detalle.precio_unitario < 0
                or type(detalle.subtotal) is not int
                or detalle.subtotal
                != detalle.cantidad * detalle.precio_unitario
            ):
                raise CierreVentaError(
                    "La venta contiene un detalle inválido"
                )

            cantidades[detalle.producto_id] += (
                detalle.cantidad
            )

            total_calculado += detalle.subtotal

        if total_calculado != venta.total:
            raise CierreVentaError(
                "La suma de los detalles no coincide "
                "con el total de la venta"
            )

        # ------------------------------------------
        # 6. BLOQUEAR PRODUCTOS
        # ------------------------------------------
        # Orden fijo para reducir conflictos
        # entre cierres simultáneos.

        productos = {}

        for producto_id in sorted(cantidades):
            producto = db.scalar(
                select(Producto)
                .where(Producto.id == producto_id)
                .with_for_update()
                .execution_options(
                    populate_existing=True
                )
            )

            if producto is None:
                raise CierreVentaError(
                    f"Producto {producto_id} no encontrado"
                )

            if (
                type(producto.stock_actual) is not int
                or producto.stock_actual < 0
            ):
                raise CierreVentaError(
                    f"Stock inválido para producto {producto_id}"
                )

            cantidad = cantidades[producto_id]

            if producto.stock_actual < cantidad:
                raise CierreVentaError(
                    f"Stock insuficiente para producto "
                    f"{producto_id}. Pago Getnet aprobado; "
                    "requiere resolución comercial. "
                    "NO reenviar SALE."
                )

            productos[producto_id] = producto

        # ------------------------------------------
        # 7. VERIFICAR MOVIMIENTOS EXISTENTES
        # ------------------------------------------

        movimiento_existente = db.scalar(
            select(MovimientoInventario.id)
            .where(
                MovimientoInventario.venta_id == venta.id,
                MovimientoInventario.tipo == "SALIDA",
            )
            .limit(1)
        )

        if movimiento_existente is not None:
            raise CierreVentaError(
                "La venta ya tiene movimientos "
                "de salida registrados. "
                "No se descontará inventario nuevamente."
            )

        # ------------------------------------------
        # 8. DESCONTAR STOCK
        # ------------------------------------------

        for producto_id in sorted(cantidades):
            producto = productos[producto_id]
            cantidad = cantidades[producto_id]

            stock_anterior = producto.stock_actual
            stock_nuevo = stock_anterior - cantidad

            producto.stock_actual = stock_nuevo

            movimiento = MovimientoInventario(
                producto_id=producto_id,
                tipo="SALIDA",
                cantidad=cantidad,
                stock_anterior=stock_anterior,
                stock_nuevo=stock_nuevo,
                motivo=(
                    f"Venta {venta.id} pagada "
                    "mediante Getnet C2C"
                ),
                venta_id=venta.id,
            )

            db.add(movimiento)

        # ------------------------------------------
        # 9. ACTUALIZAR ESTADOS
        # ------------------------------------------

        intento.estado = "APROBADO"
        intento.detalle_estado = (
            "Pago aprobado y validado mediante "
            "Getnet Cloud. Venta confirmada."
        )

        venta.estado = "PAGADA"

        # ------------------------------------------
        # 10. CONFIRMAR CAMBIOS ATÓMICAMENTE
        # ------------------------------------------

        db.flush()
        db.commit()

        return {
            "venta_id": venta_id,
            "intento_id": intento_id,
            "estado_venta": "PAGADA",
            "estado_intento": "APROBADO",
            "total": total_calculado,
            "productos_actualizados": len(productos),
            "inventario_descontado": True,
            "cierre_confirmado": True,
        }

    except Exception:
        db.rollback()
        raise
