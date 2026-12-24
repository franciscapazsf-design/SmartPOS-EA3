# Backlog EA3 — Continuidad de las historias EA1

Corte 24/12/2026. Basado en la planificación de EA1 y resultados documentados en los informes EA2/EA3. Se conservan prioridad y alcance; los 48 story points y 112 horas de referencia no son horas efectivamente ejecutadas.

| HU | Prioridad | Entregable original | Estado / evidencia al corte | Pendiente |
|---|---|---|---|---|
| HU01 | Must | Ambiente y selección POS | Demostrado UAT: perfil, POLL, listado y sucursal | Verificar después de caída UAT |
| HU02 | Must | Venta de prueba | Venta #6 UAT $1.900 y cierre comercial comprobados | Repetir demo autorizada al restablecer UAT |
| HU03 | Must | Anulación de prueba | 102 implementado y validado local | Prueba física autorizada |
| HU04 | Must | Cierre de prueba | 103 implementado y validado local | Prueba física al final |
| HU05 | Must | Detalle y complementarios | 105, 109 UAT; 117 y 121 informados; 129 atendido | 108, webhook UAT; capturas 117/121, 109 impresión y 129 desatendido |
| HU06 | Must | Estados y resultados | Gestión de incierto, aprobación y cierre; pruebas locales | Revalidar reconciliación externa |
| HU07 | Must | Verificación justificada | Cloud y 99 solo lectura UAT; RF08 local | Recuperación física de venta incierta |
| HU08 | Must | Evidencias por escenario | Fichas por folio y evidencias locales | Consolidar faltantes y sanitizar |
| HU09 | Should | Historial | Filtros RF10 y panel C2C probados local | Capturas finales |
| HU10 | Should | Indicadores | RF11 local; reportes comerciales comprobados | Captura RF11 |
| HU11 | Must | Pruebas técnicas | 62 aprobadas y 92,58% de líneas de lógica C2C en copia evaluada | Repetir en commit final; sesión documentada con usuario |
| HU12 | Must | Documentación técnica | Informe, ejecutivo, manual y README elaborados | Incorporar README a Git, obtener enlace/hash, completar capturas del manual |

## Kanban de cierre (sin modificar alcance)

**Hecho en versión evaluada:** panel C2C y comandos; cierre comercial; semántica de consulta POS 99; automatización local; informe, ejecutivo, manual y documentación técnica redactados.

**En revisión:** integración README y documentación en el repositorio de entrega; auditoría de archivos y credenciales; confirmación del último commit; evidencia RF11 y productos; repetición de pruebas en la versión de entrega.

**Bloqueado por UAT:** físico 102, 108, 103; confirmación 109 impresión y 129 desatendido; validación real del webhook/recuperación.

**Por hacer antes de defensa:** sesión con usuario final registrada; presentación y guion; demo/recording con contingencia local; evidencia de 117, 121; saneamiento de capturas; preparar video con cámara y máximo 15 minutos.

La columna Hecho no implica aprobación UAT ni cierre de todos los RF. No se alteran retrospectivamente EA1/EA2 ni se inventan commits.
