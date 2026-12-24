# Arquitectura final y modelo de datos — SmartPOS V2

Versión de referencia: código integrado con ajuste Consulta POS 99, 23/12/2026. Continuidad EA1/EA2 → EA3.

## Diagrama de componentes

```mermaid
flowchart LR
    A["Analista Getnet"] --> F["React / Vite<br/>Dashboard, productos, inventario, ventas, pagos, C2C y reportes"]
    F -->|"HTTP JSON; /api-pruebas"| API["FastAPI<br/>routers + schemas"]
    API --> S["Servicios de negocio<br/>reglas, idempotencia, cierre"]
    API --> C["Componente c2c116<br/>contratos, sesión, interpretación, historial"]
    S --> ORM["SQLAlchemy<br/>modelos y transacciones"]
    C --> ORM
    ORM --> PG[("PostgreSQL")]
    C -->|"SIMULADO / HTTP interceptado"| M["Simulador local"]
    C -->|"UAT autorizado / HTTPX"| G["Getnet Cloud C2C 1.16"]
    G <-->|"Operación / respuesta"| P["POS físico de prueba"]
    G -.->|"Webhook: previsto, UAT pendiente"| API
```

- Presentación: `frontend/src/App.jsx`, `IntegracionGetnet.jsx`, `ComandosC2C.jsx`, componentes de seguimiento, historial, reportes y matriz.
- Aplicación: `main.py` integra los routers. Pydantic valida entradas; C2C tiene validación explícita de objetos JSON y parámetros del manual.
- Dominio: `app/services/*` maneja reglas y el cierre comercial; `app/c2c116/manual.py`, `preparar.py`, `respuestas.py`, `entorno.py`, `servicio.py`, `cierre_comercial.py`, `informes.py` separan responsabilidades.
- Infraestructura: `app/database.py`, modelos ORM y `app/c2c116/modelo.py` conservan estado y evidencias. `simulador.py` ofrece transporte ficticio; HTTPX conecta al ambiente autorizado.
- Decisiones: responsabilidad única por módulo y separación de capas; inyección de sesión por Depends y transporte sustituible para pruebas; reserva, unicidad y transacción comercial para evitar doble ejecución. No se afirma una implementación completa de todos los principios SOLID.
- La llamada UAT es externa y puede fallar después de enviar. Por eso se registra el folio y se comprueba el resultado antes de cerrar o repetir.

## Modelo relacional

```mermaid
erDiagram
    PRODUCTOS ||--o{ DETALLE_VENTAS : integra
    VENTAS ||--o{ DETALLE_VENTAS : contiene
    VENTAS ||--o{ INTENTOS_PAGO : tiene
    PRODUCTOS ||--o{ MOVIMIENTOS_INVENTARIO : registra
    VENTAS |o--o{ MOVIMIENTOS_INVENTARIO : origina
    INTENTOS_PAGO ||--o{ EVIDENCIAS_VALIDACION : documenta
    PRODUCTOS {
      int id PK
      string sku UK
      string nombre
      int precio
      int stock_actual
      int stock_minimo
      boolean activo
    }
    VENTAS {
      int id PK
      int total
      string estado
      datetime fecha
    }
    DETALLE_VENTAS {
      int id PK
      int venta_id FK
      int producto_id FK
      int cantidad
      int precio_unitario
      int subtotal
    }
    INTENTOS_PAGO {
      int id PK
      int venta_id FK
      int monto
      string estado
      string clave_idempotencia UK
      string id_transaccion_getnet UK
      string ticket_number
      datetime fecha_inicio_envio
      string detalle_estado
      datetime fecha_creacion
      datetime fecha_actualizacion
    }
    MOVIMIENTOS_INVENTARIO {
      int id PK
      int producto_id FK
      int venta_id FK
      string tipo
      int cantidad
      int stock_anterior
      int stock_nuevo
      string motivo
      datetime fecha
    }
    EVIDENCIAS_VALIDACION {
      int id PK
      int intento_id FK
      string escenario
      string resultado
      string origen
      string observaciones
      string referencia_evidencia
      datetime fecha_creacion
    }
    C2C_OPERACIONES {
      string folio PK
      string origen
      string pos
      string clave
      datetime fecha
      int intento_id
      string motivo
      string correlacion UK
      string ocupacion UK
      string negocio UK
      boolean asincrono
      string referencia
      string estado
      json esperado
      json resumen
      json aviso
    }
```

`c2c_operaciones.intento_id` es una referencia lógica opcional (no FK SQL). Las restricciones ORM exactas prevalecen sobre la representación gráfica. Las tablas de informe se consultan, no hay una tabla independiente de dashboard/reportes. RF09–RF12 usan `evidencias_validacion`; la bitácora C2C mantiene un registro técnico distinto.

## Secuencia de una venta UAT

```mermaid
sequenceDiagram
    actor A as Analista
    participant F as SmartPOS
    participant S as FastAPI
    participant B as PostgreSQL
    participant G as Getnet / POS
    A->>F: Preparar venta e intento
    F->>S: Crear intento
    S->>B: Registrar venta PENDIENTE e intento CREADO
    A->>F: Confirmar solicitud 100
    F->>S: Ejecutar comando
    S->>B: Reservar y conservar referencia
    S->>G: Enviar solicitud una vez
    alt Respuesta aprobada y coherente
        G-->>S: Respuesta POS
        S->>B: Validar y cerrar venta, intento y stock
        B-->>S: Estado persistido
        S-->>F: Resultado para consultas
    else Resultado incierto o discrepante
        S->>B: Guardar estado y folio
        S-->>F: No reenviar; consultar con referencia
    end
```

Evidencia de la venta #6: 22/12/2026, monto $1.900, intento 4, referencia Getnet 1004532, movimiento de salida 10 → 9. Consultas UAT posteriores de solo lectura validaron referencia original, monto y ticket. No extrapolar a todas las operaciones.
