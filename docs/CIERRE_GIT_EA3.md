# Revisión y cierre Git de SmartPOS V2

## 1. Incorporar documentación sin sobrescribir el trabajo anterior

Extrae el ZIP en una carpeta aparte. Copia README.md, docs/, tools/, y únicamente los cuatro archivos auxiliares incluidos en backend/ a tu raíz SmartPOS, **conservando una copia del README previo si existe**. En la raíz integra las líneas de `ignore_EA3.txt` en el .gitignore existente; no sustituyas las reglas previas. No copies ni modifiques .env. No reemplaces backend/app, main.py, frontend/src, configuración, venv, package-lock.json, base de datos o historial Git.

## 2. Revisar desde la raíz real en PowerShell

```powershell
Set-Location "$env:USERPROFILE\SmartPOS"
git status --short
git log -10 --oneline
git rev-parse --short HEAD
git branch --show-current
git diff --stat
git diff --check
& ".\backend\.venv\Scripts\python.exe" .\tools\auditar_git_ea3.py
```

Estos comandos no realizan commit, push, limpieza, ni edición. La auditoría lista posibles archivos sensibles rastreados o mencionados en historial y coincidencias de secretos en texto por heurística; no muestra el valor de las coincidencias. No garantiza ausencia de secretos. Revisa también capturas, archivos binarios, copias y commits antiguos antes de compartir. Si Git no está en PATH usa `& "C:\Program Files\Git\cmd\git.exe"` en lugar de `git`. Si existe algún hallazgo, no publicar; clasificar y resolver. No usar git add . a ciegas.

## 3. Hacer check de la versión a entregar

- Confirmar rama, último commit y cambios realmente realizados (no reescribir historial).
- Verificar que el código integrado contiene `backend/app/c2c116/` y `frontend/src/ComandosC2C.jsx`.
- Repetir las pruebas de README y build de frontend. Guardar salida y hash final juntos en un directorio de evidencia sanitizada. El ZIP solo reproduce los resultados del corte previo.
- Revisar que docs/openapi_ea3.json coincide con el último código. Generarlo de nuevo desde backend con el entorno local de ensayo:
  `& ".\.venv\Scripts\python.exe" -c "import json; from main import app; from pathlib import Path; Path('../docs/openapi_ea3.json').write_text(json.dumps(app.openapi(), ensure_ascii=False, indent=2), encoding='utf-8')"`

## 4. Registrar cambios reales (solo después de revisión)

Agregar explícitamente los archivos de documentación, no archivos secretos ni datos. Si ya tienes cambios de aplicación pendientes, revisar y registrar primero esos cambios reales después de pruebas. Conservar el historial existente de cambios.

```powershell
git add README.md docs tools backend/requirements-ea3.txt backend/.env.ea3.example backend/inicializar_bd_ea3.py backend/medir_cobertura_ea3.py .gitignore
git diff --cached --stat
git diff --cached --check
& ".\backend\.venv\Scripts\python.exe" .\tools\auditar_git_ea3.py
# Solo cuando la revisión de los cambios y la auditoría estén correctas:
git commit -m "docs: finalizar documentacion tecnica y trazabilidad EA3"
git status --short
git rev-parse HEAD
git log -10 --oneline
```

Si la auditoría marca una alerta o existen cambios preparados que no pertenecen a esta documentación, resolver antes del commit. La plantilla y .gitignore no protegen archivos que ya eran rastreados. Un secreto en un commit antiguo obliga a detener publicación, revocar/rotar el secreto y coordinar la limpieza del historial, sin hacerlo de forma automática.

## 5. Publicación académica

Comprobar en el repositorio remoto que el commit actual está presente, que la URL corresponde a SmartPOS y que el evaluador puede acceder. Compartir preferentemente acceso privado autorizado; no abrir un repositorio público con información de Getnet. No ejecutar push antes de la revisión. Incorporar a informe EA3 la URL real del proyecto y el hash final. Adjuntar una captura del historial o exportar salida Git sin credenciales. El backlog de este paquete refleja hechos documentados, no sustituye los commits originales.

**Registro de cierre:** URL Git: por confirmar · Rama: por confirmar · Hash de entrega: por confirmar · Pruebas en ese hash: por ejecutar · Acceso del evaluador: por confirmar.
