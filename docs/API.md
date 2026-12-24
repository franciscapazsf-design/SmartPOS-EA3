# API SmartPOS — contrato de la versión evaluada

SmartPOS API 0.4.0 (versión declarada en FastAPI). Local: http://127.0.0.1:8000. Swagger en `/docs`, esquema en `/openapi.json`. Se adjunta [OpenAPI generado a partir del código](openapi_ea3.json), sin invocar operaciones externas.

| Método | Ruta | Finalidad |
|---|---|---|
| GET | /, /health | Inicio y salud local (no verifica POS) |
| GET, POST | /productos/ | Catálogo y alta de producto |
| GET, PUT | /productos/{producto_id} | Consulta y edición de producto |
| GET, POST | /inventario/movimientos | Historial y registro de movimientos |
| GET | /inventario/alertas | Stock mínimo |
| GET, POST | /ventas/ | Listar y registrar ventas |
| GET | /ventas/{venta_id} | Detalle |
| POST | /pagos/intentos | Crear intento idempotente |
| GET | /pagos/intentos/{intento_id} | Detalle del intento |
| GET | /pagos/ventas/{venta_id}/intentos | Intentos de una venta |
| POST | /pagos/intentos/{intento_id}/preparar-getnet | Preparación de solicitud |
| POST | /pagos/intentos/{intento_id}/conciliar-pos | Conciliación POS heredada |
| POST | /pagos/intentos/{intento_id}/conciliar-cloud | Conciliación Cloud heredada |
| GET | /pagos/intentos/{intento_id}/simulacion-rf08 | Comparaciones RF08 locales |
| GET, POST | /evidencias-validacion | Consultar/registrar evidencias |
| GET | /evidencias-validacion/{evidencia_id} | Detalle de evidencia |
| POST | /evidencias-validacion/simulacion-rf08 | Generar y persistir ensayo RF08 |
| GET | /evidencias-validacion/resumen/indicadores | Agregados RF11 |
| GET | /evidencias-validacion/matriz/escenarios | Matriz RF12 |
| GET | /integracion-getnet/configuracion | Estado de configuración |
| POST | /integracion-getnet/autenticacion/verificar | Verifica autenticación real |
| GET, POST | /integracion-getnet/perfil | Consultar/guardar perfil temporal |
| POST | /integracion-getnet/conexion/verificar | POLL real |
| GET | /integracion-getnet/comandos/panel | Catálogo, sesión, historial |
| POST | /integracion-getnet/comandos/ejecutar/{clave} | Ejecutar operación C2C |
| POST | /integracion-getnet/comandos/intentos | Preparar venta/intento |
| POST | /integracion-getnet/comandos/confirmar-venta | Confirmar cierre, sin reenviar |
| POST | /integracion-getnet/comandos/aviso/{token} | Recepción de callback; excluida de OpenAPI deliberadamente; UAT pendiente |

En el panel C2C existen controles de origen local y sesión. Las rutas POST requieren JSON y el origen permitido por el frontend. Para parámetros variables de `ejecutar/{clave}`, consulta el catálogo y el preview de la pantalla Comandos C2C; el OpenAPI no enumera todos los cuerpos porque esa ruta valida el objeto JSON dinámicamente. Las rutas heredadas de Getnet no son simuladores y no deben usarse desde un clon académico con credenciales reales. No invocar rutas POST de cobro mediante Swagger en una demostración.

**Prueba no destructiva:** `GET /health` → `{"status":"OK","servicio":"SmartPOS Backend"}`. Para confirmar DB: `GET /productos/` (base local). Para validar flujo C2C, usa la interfaz local y el ambiente autorizado.

El contrato distingue códigos HTTP de SmartPOS, código de respuesta externo de API y ResponseCode del POS. Un HTTP 200 o código API 1 no basta para declarar una transacción APROBADA. Deben comprobarse función, código POS, referencias y campos relevantes del caso.

**Estados y control de errores:** validación 422, conflicto/regla 409, origen no permitido 403, operación en curso 429, problemas de persistencia 503 (según ruta). INCIERTO se conserva como estado técnico; no implica autorización para reenviar. La ficha técnica omite campos sensibles o no permitidos. La matriz RF12 distingue pruebas automatizadas, simulaciones y escenarios pendientes.
