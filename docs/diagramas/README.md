# Diagramas de arquitectura y datos — SmartPOS V2

Versión de referencia: integración C2C 1.16 con ajuste Consulta POS 99, 23/12/2026; pruebas locales repetidas el 24/12/2026.

## Contexto C4 (nivel 1)

![Contexto del sistema](SmartPOS_C4_Contexto.png)

## Arquitectura final (nivel 2 con detalle del backend)

![Arquitectura final](SmartPOS_Arquitectura_Final.png)

## Modelo de datos relacional

![Modelo de datos](SmartPOS_Modelo_Datos.png)

Fuentes del modelo: backend/app/models/*.py y backend/app/c2c116/modelo.py. La bitácora c2c_operaciones tiene una referencia lógica a intento_id, no una restricción FK.

El simulador no se conecta a Getnet. El webhook externo sigue pendiente de validación UAT. La versión representada es la copia integrada verificada; contrastar con el commit de entrega.

Cada figura dispone de una versión vectorial SVG editable. Documentación complementaria: [arquitectura y datos](../ARQUITECTURA_Y_DATOS.md), [contrato API](../API.md) y [OpenAPI](../openapi_ea3.json), incluidos en el paquete de documentación Git EA3.
