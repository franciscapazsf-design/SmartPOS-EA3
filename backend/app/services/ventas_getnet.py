
import os
from dotenv import load_dotenv

load_dotenv()


class VentaGetnetError(Exception):
    pass


def preparar_venta_getnet(
    monto: int,
    numero_ticket: str,
    numero_venta: int,
    numero_intento: int
):
    """
    Prepara y valida una solicitud de venta C2C.

    IMPORTANTE:
    Esta función NO envía la venta a Getnet.
    """

    # 1. Obtener configuración del terminal
    id_terminal = os.getenv("GETNET_ID_TERMINAL")
    id_sucursal = os.getenv("GETNET_ID_SUCURSAL")
    serial_number = os.getenv("GETNET_SERIAL_NUMBER")

    if not all([
        id_terminal,
        id_sucursal,
        serial_number
    ]):
        raise VentaGetnetError(
            "Falta configurar el terminal Getnet"
        )

    # 2. Validar monto
    if not isinstance(monto, int) or isinstance(monto, bool):
        raise VentaGetnetError(
            "El monto debe ser un número entero"
        )

    if monto <= 0:
        raise VentaGetnetError(
            "El monto debe ser mayor a cero"
        )

    # 3. Validar número de ticket
    if (
        not isinstance(numero_ticket, str)
        or not numero_ticket.strip()
        or len(numero_ticket) > 24
    ):
        raise VentaGetnetError(
            "El número de ticket debe tener entre 1 y 24 caracteres"
        )

    # 4. Validar sucursal
    try:
        sucursal = int(id_sucursal)
    except ValueError as error:
        raise VentaGetnetError(
            "El ID de sucursal debe ser numérico"
        ) from error

    # 5. Validar identificadores
    if (
        not isinstance(numero_venta, int)
        or isinstance(numero_venta, bool)
        or numero_venta <= 0
    ):
        raise VentaGetnetError(
            "El número de venta debe ser un entero positivo"
        )

    if (
        not isinstance(numero_intento, int)
        or isinstance(numero_intento, bool)
        or numero_intento <= 0
    ):
        raise VentaGetnetError(
            "El número de intento debe ser un entero positivo"
        )

    # 6. Crear identificador de correlación
    custom_id = (
        f"SP-V{numero_venta}-I{numero_intento}"
    )

    if len(custom_id) > 25:
        raise VentaGetnetError(
            "El identificador de correlación supera 25 caracteres"
        )

    # 7. Preparar solicitud SALE
    solicitud = {
        "idTerminal": id_terminal,
        "idSucursal": sucursal,
        "serialNumber": serial_number,
        "command": 100,
        "amount": monto,
        "ticketNumber": numero_ticket,
        "customId": custom_id,
        "printOnPos": True,
        "saleType": 0,
        "employeeId": 1,
        "softwareName": "SmartPOS",
        "softwareVersion": "1.0"
    }

    return solicitud
