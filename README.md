# SmartPOS V2

**Francisca Paz Soto Fernández** · Ingeniería en Informática · Instituto Profesional San Sebastián  
Taller de Integración Profesional · Versión documental EA3, 24/12/2026

## 1. Descripción y alcance

Herramienta interna de referencia para analistas de integración de Getnet Chile. Centraliza la preparación y ejecución de pruebas C2C 1.16 en UAT, consulta y trazabilidad de operaciones, y el flujo comercial de productos, inventario, ventas y pagos en SmartPOS. Conserva los 12 requerimientos funcionales y objetivos de EA1, y la base implementada en EA2.

**No es un sistema productivo ni una certificación oficial de Getnet.** Está destinado a un entorno local de laboratorio, con POS de prueba autorizado. El panel distingue respuesta simulada, resultado UAT y resultado incierto.

- **Frontend:** React + Vite, JavaScript, CSS.
- **Backend:** Python + FastAPI, SQLAlchemy, HTTPX.
- **Persistencia:** PostgreSQL; importes enteros CLP; modelos con restricciones de unicidad.
- **Integración externa:** API Getnet C2C UAT y POS físico de pruebas. Autenticación y sesión se gestionan en el backend.

### Inicio rápido (instalación existente)

1. Inicia PostgreSQL local.
2. Abre dos terminales PowerShell en la raíz del proyecto.
3. Ejecuta el backend y el frontend según la sección 4.
4. Abre SmartPOS y comprueba el estado Backend conectado.

Si es una instalación nueva, realiza primero la sección 3.

## 2. Arquitectura y estructura

```text
SmartPOS/
├── backend/
│   ├── main.py                       # FastAPI y routers
│   ├── app/
│   │   ├── database.py               # motor SQLAlchemy y sesión
│   │   ├── models/                   # dominio persistido
│   │   ├── schemas/                  # modelos de entrada/salida
│   │   ├── routers/                  # endpoints del negocio y evidencias
│   │   ├── services/                 # coordinación y reglas preexistentes
│   │   └── c2c116/                   # contratos, contexto, servicio y bitácora
│   ├── tests/test_c2c116.py           # suite local con Postgres y HTTP interceptado
│   ├── requirements-ea3.txt          # dependencias verificadas de referencia
│   ├── .env.ea3.example              # plantilla sin credenciales reales
│   ├── inicializar_bd_ea3.py          # arranque de una BD nueva de ensayo
│   └── medir_cobertura_ea3.py        # medición reproducible
├── frontend/
│   ├── src/                          # vistas React y componentes
│   ├── package.json
│   └── vite.config.js               # proxy /api-pruebas → API local 8000
├── docs/                             # arquitectura, API, backlog y pruebas
└── tools/                            # auditoría Git de solo lectura
```

El navegador consume FastAPI a través del proxy de Vite. Los routers delegan validación, coordinación y persistencia a servicios y modelos. El componente `c2c116` encapsula el catálogo de comandos, prepara solicitudes, interpreta respuestas, controla sesión/concurrencia y registra la bitácora. La confirmación comercial exige referencias coherentes antes de cerrar una venta y actualizar inventario en una transacción. Consultar [arquitectura y modelo final](docs/ARQUITECTURA_Y_DATOS.md) y [API](docs/API.md).

## 3. Requisitos e instalación (Windows / PowerShell)

Versiones de referencia del entorno evaluado: Python 3.12.16, Node.js 24.24.0, npm 11.21.3; React/Vite según `frontend/package.json` y PostgreSQL local. Se necesita Git y PostgreSQL (pgAdmin opcional). Las versiones exactas de paquetes Python verificadas están en `backend/requirements-ea3.txt`.

### Si ya tienes SmartPOS instalado

No vuelvas a crear la base ni reemplaces la venv, el archivo `.env`, los paquetes originales o los datos existentes. Abre el proyecto en VS Code y continúa en la sección 4. Mantén un respaldo antes de actualizar.

### Para un clon nuevo de evaluación

1. Obtén acceso al repositorio privado autorizado de SmartPOS V2, clónalo con Git y abre su carpeta raíz. El paquete documental complementa el repositorio; no contiene el código completo.
2. En pgAdmin crea una base vacía llamada `smartpos_demo_ea3` y otra llamada `smartpos_test_db` para ejecutar las pruebas (mismo usuario local con permiso de crear tablas/esquemas). No importes una base de datos de UAT ni producción.
3. Instala el backend:

```powershell
Set-Location backend
py -3.12 -m venv .venv
& ".\.venv\Scripts\python.exe" -m pip install -r requirements-ea3.txt
Test-Path .env
# Solo si devuelve False:
Copy-Item .env.ea3.example .env
notepad .env
```

En `.env`, sustituye únicamente USUARIO y CLAVE_LOCAL por las credenciales de tu PostgreSQL; conserva el nombre de BD de demostración y `SMARTPOS_C2C_MODO=SIMULADO`. Las demás variables quedan vacías. Si la contraseña tiene caracteres reservados de URL, codifícalos. La plantilla y los archivos de dependencias son una referencia para una instalación nueva; no sustituyen los de una instalación existente.

4. Inicializa las tablas (solo BD nueva de demostración, no hace DROP ni carga información comercial):

```powershell
$env:SMARTPOS_C2C_MODO = "SIMULADO"
& ".\.venv\Scripts\python.exe" inicializar_bd_ea3.py
Set-Location ..
Set-Location frontend
# Si existe package-lock.json:
npm ci
# Si no existe, usa npm install en lugar de npm ci.
npm run build
```

`create_all` no migra estructuras antiguas: para una base de ensayo existente conserva el esquema actualizado y los respaldos de EA3.

## 4. Ejecutar la aplicación

Se usan dos terminales independientes desde la raíz de SmartPOS.

**Terminal 1 — backend, modo simulado**

```powershell
Set-Location backend
$env:SMARTPOS_C2C_MODO = "SIMULADO"
& ".\.venv\Scripts\python.exe" -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — frontend**

```powershell
Set-Location frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

- SmartPOS: http://127.0.0.1:5173/
- Salud de la API: http://127.0.0.1:8000/health
- Swagger: http://127.0.0.1:8000/docs
- OpenAPI: http://127.0.0.1:8000/openapi.json

El modo simulado del panel C2C no envía solicitudes a Getnet ni crea ventas comerciales pagadas. Para detener cada servidor, pulsa Ctrl+C en su propia terminal. Utiliza un perfil vacío y una BD de laboratorio; no invoques las rutas heredadas de autenticación/conexión real. El estado “Backend conectado” no confirma la disponibilidad de Getnet.

### Modo UAT y POS físico autorizado

El modo UAT debe ser habilitado exclusivamente por personal autorizado. En el archivo .env configura `GETNET_BASE_URL` y `GETNET_UAT_BASE_URL_AUTORIZADA` con la misma URL UAT autorizada por la organización y admitida por el backend. Las credenciales y terminal son datos privados; pueden configurarse mediante el perfil temporal de Integración C2C. No compartas el archivo .env. Reinicia Uvicorn con `$env:SMARTPOS_C2C_MODO = "UAT"`. Verifica versión, autenticación, terminal asignado y POLL 106 antes de realizar una operación. No selecciones terminales ajenos. Webhook queda deshabilitado si no está configurado y autorizado.

## 5. Flujos de uso

| Pantalla | Acción |
|---|---|
| Dashboard | Consultar ventas pagadas, indicadores comerciales, stock y RF11. |
| Productos | Crear y editar catálogo de prueba. |
| Inventario | Registrar entradas/salidas y consultar alertas/historial. |
| Ventas | Registrar y consultar venta y detalle. |
| Pagos | Consultar intentos por ID de venta; ver historial RF09–RF10 y ejecutar comparación RF08 solo con intento pendiente. |
| Integración C2C | Configurar perfil, comprobar conexión, preparar comandos, ejecutar una sola vez, verificar resultado, descargar ficha y revisar matriz RF12. |
| Reportes | Consultar ingresos, ventas e inventario persistidos. |

Para operar sin acceso UAT, utiliza el panel SIMULADO y una base local de ensayo. Las fichas UAT históricas conservan su origen y fecha; no representan nuevas operaciones. Para los procedimientos paso a paso, consulta el manual de usuario de SmartPOS V2 (entregado como documento independiente).

### Resultado confirmado y resultado incierto

En UAT, la venta #6, intento #4, monto $1.900, ticket SMARTPOS-6-4 y referencia Getnet 1004532 ilustran un flujo real de prueba documentado el 22–23/12/2026. Se verificó venta PAGADA, intento APROBADO, inventario 10 → 9 y reportes coherentes. No son datos precargados automáticamente en un clon nuevo.

Si el resultado queda INCIERTO, conservar folio/referencia y no reenviar. Si hay ID conocido, justificar Consulta Cloud o Consulta POS 99, verificar venta original, monto y ticket. El ID técnico nuevo de la solicitud 99 no necesariamente coincide con el ID de la venta consultada. No confirmar discrepancias ni repetir cobros. Una anulación o devolución técnica no revierte automáticamente la venta ni el inventario en esta versión.

### Catálogo C2C 1.16

| Preparación | Operaciones | Consultas / terminal |
|---|---|---|
| Versión API, auth, listar POS, POS por sucursal, POLL 106 | Venta 100, anulación 102, devolución 108, detalle 105, duplicado 109, cierre 103 | Consulta Cloud, consulta POS 99, identidad 121, modo 129, impresión 117 |

La recepción de avisos asíncronos se prueba localmente; no se acredita UAT externo. El duplicado 109 es reimpresión/consulta de comprobante, no la prueba de prevención de un envío duplicado.

## 6. Pruebas automatizadas

Se ejecutan sin POS físico ni UAT. La suite `test_c2c116.py` conecta a PostgreSQL `smartpos_test_db`, crea un esquema temporal por prueba, intercepta HTTP hacia Getnet y revierte la transacción. No usar una configuración de producción. Verifica que DATABASE_URL apunte a PostgreSQL local y que `smartpos_test_db` exista en ese mismo servidor. La suite usa ese nombre de base con las credenciales locales configuradas.

Desde backend, en una terminal separada:

```powershell
$env:SMARTPOS_C2C_MODO = "SIMULADO"
& ".\.venv\Scripts\python.exe" -m unittest discover -s tests -p test_c2c116.py -v
& ".\.venv\Scripts\python.exe" medir_cobertura_ea3.py > cobertura_EA3.json
```

Resultados de referencia de la copia integrada con el ajuste de Consulta POS 99: 62/62 pruebas aprobadas el 23/12/2026 y repetición satisfactoria el 24/12/2026 (4,712 s). La medición de cobertura corresponde al 23/12:
- 62 pruebas ejecutadas y aprobadas, cero errores, fallos u omitidas.
- Lógica C2C: 1.035 / 1.118 líneas ejecutables = **92,58 %**.
- Infraestructura C2C: 316 / 336 = 94,05 %.
- Servicios previos: 421 / 1.846 = 22,81 % con esta misma suite.

Se trata de cobertura de líneas, no de ramas ni cobertura global del backend. Mezcla pruebas unitarias e integración local. Resultado no equivalente a una certificación UAT. Ver `docs/cobertura.json`, `docs/pruebas.log` y `docs/SHA256_version_evaluada.txt`. Repite la suite en el código que se vaya a evaluar. La prueba formal con usuario final permanece pendiente de registro.

## 7. Estado de validación (24/12/2026)

- Evidencia UAT positiva disponible: versión API, autenticación, listado, sucursal, POLL 106, venta 100, Cloud, POS 99, duplicado 109 (consulta sin impresión), detalle 105 y modo 129 atendido; once operaciones.
- 117 y 121: ejecución informada sin respaldo técnico incorporado al corte documental.
- 102, 108 y 103: implementados y probados localmente; validación física pendiente por indisponibilidad UAT reportada.
- Duplicado con impresión: resultado digital incierto. Modo 129 desatendido: valor devuelto diferente al solicitado. Ambos resultados permanecen sin confirmación.
- Webhook real, recuperación de una venta originalmente incierta en POS y sesión formal con usuario final pendientes.
- Conciliación comercial de anulaciones/devoluciones: revisión separada.

Ver [backlog y seguimiento](docs/BACKLOG_EA3.md).

## 8. Protección de credenciales y evidencias

No versionar .env, claves, tokens, cookies de sesión, respaldos de BD, archivos de perfiles, dependencias instaladas o evidencias crudas con datos personales o de tarjetas. Usa enmascaramiento y campos autorizados/sanitizados en fichas. No exponer el backend fuera de localhost. Un .gitignore no elimina archivos que ya se rastreaban ni secretos del historial Git. Revisa también el historial antes de compartir el enlace; si encuentras un secreto, detén la publicación y coordina su revocación/rotación y limpieza. No incluyas el manual técnico interno de Getnet en un repositorio público sin autorización.

## 9. Solución de problemas

| Situación | Acción |
|---|---|
| Backend desconectado | Revisar Uvicorn, PostgreSQL y la ruta /health. |
| No abre el frontend | Comprobar que Vite está ejecutando en el puerto 5173. |
| CLI no reconoce Python o npm | Confirmar que Python, Node y npm están instalados; abrir una terminal nueva. |
| Error de conexión a la base | Revisar DATABASE_URL de forma local, servicio PostgreSQL y permisos; no publicar la contraseña. |
| UAT no disponible | Registrar la incidencia; usar SIMULADO para pruebas locales sin transmitir operaciones. |
| Transacción incierta | Conservar el folio y consultar la referencia conocida antes de cualquier otra acción. |

## 10. Documentación y trazabilidad de versión

- [Arquitectura y datos](docs/ARQUITECTURA_Y_DATOS.md)
- [Contrato API](docs/API.md) y [OpenAPI](docs/openapi_ea3.json)
- [Backlog actualizado](docs/BACKLOG_EA3.md)
- [Comprobación y cierre Git](docs/CIERRE_GIT_EA3.md)
- [Verificación local del paquete documental](docs/VERIFICACION_PAQUETE_EA3.md)
- Informe técnico EA3, informe ejecutivo de 2 páginas y manual de usuario: entregables académicos separados.

Los commits históricos documentados incluyen `0631654` y `ec0331d`. No identifican necesariamente la versión más reciente del repositorio. Para reproducir la evaluación, registra la rama, el hash de HEAD y el resultado de las pruebas de esa versión. Consulta el procedimiento de revisión Git enlazado en esta sección.

- [Validacion final en Windows](docs/VALIDACION_FINAL_WINDOWS.md): 62/62 pruebas aprobadas y 92,16% de cobertura de logica C2C.
