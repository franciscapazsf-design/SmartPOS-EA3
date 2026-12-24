"""Auditoría orientativa y de solo lectura. No muestra valores ni modifica Git."""
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys

git = shutil.which("git")
if not git:
    candidato = Path(r"C:\Program Files\Git\cmd\git.exe")
    git = str(candidato) if candidato.is_file() else None
if not git:
    raise SystemExit("No encuentro Git. Instálalo o comprueba su ruta.")
def run(*args):
    return subprocess.run(
        [git, *args], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True
    ).stdout

try:
    root = Path(run("rev-parse", "--show-toplevel").decode("utf-8").strip())
except subprocess.CalledProcessError:
    raise SystemExit("Ejecuta desde la raíz de SmartPOS con Git inicializado.")
def rg(*args):
    return run("-C", str(root), *args)

def names(data):
    return {p.decode("utf-8", "replace") for p in data.split(b"\0") if p}

def sensitive(p):
    path = PurePosixPath(p)
    name = path.name.lower()
    if name in (".env.example", ".env.ea3.example", ".env.sample", ".env.template"):
        return False
    if name == ".env" or name.startswith(".env."):
        return True
    if name.endswith((".pem", ".key", ".p12", ".pfx", ".dump", ".backup", ".sqlite", ".sqlite3", ".db", ".bak")):
        return True
    if name in ("credentials.json", "secrets.json", "client_secret.json", "id_rsa", "id_ed25519"):
        return True
    return any(x.lower() in (".venv", "venv", "node_modules", "__pycache__", "evidencias_crudas", "dist") or x.lower().startswith("smartpos_respaldo") for x in path.parts)

# Regla heurística: claves de configuración con valores literales, PEM, URL con credenciales.
# Excluye placeholders obvios; prioriza detectar casos para que la autora los revise.
rules = (
    re.compile(r"(?im)^\s*(?:export\s+)?(?:GETNET_CLIENT_SECRET|GETNET_CLIENT_ID|SMARTPOS_WEBHOOK_TOKEN|DATABASE_URL|PASSWORD|API_KEY|ACCESS_TOKEN)\s*=\s*['\"]?([^\s'\"#]+)"),
    re.compile(r"(?i)(-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----)"),
    re.compile(r"(?i)(?:postgres(?:ql)?(?:\+[a-z0-9_]+)?|mysql(?:\+[a-z0-9_]+)?):\/\/([^\s'\"<>]+:[^\s'\"<>]+@[^\s'\"<>]+)"),
    re.compile(r"(?i)['\"](?:clientSecret|client_secret|access_token|api_key|authorization)['\"]\s*:\s*['\"]([^'\"]{8,})['\"]"),
)
def plausible(value):
    lower=value.lower()
    if not lower or lower in ("none", "null", "true", "false", "simulado", "uat", "authorization", "bearer", "invalid"):
        return False
    if lower.startswith(("$", "<", "{", "os.", "getenv(", "f\"")):
        return False
    if any(x in lower for x in ("usuario:clave_local", "username:password", "simulador.invalid", "demo:demo@", "user:password@", "example", "placeholder", "ficticio", "prueba", "test-secret", "testsecret", "secret-test", "mock", "os.getenv", "getnet_client_secret", "smartpos_webhook_token")):
        return False
    return True

def suspect(blob):
    if len(blob) > 4_000_000 or b"\x00" in blob[:2048]:
        return None
    text = blob.decode("utf-8-sig", "replace")
    for rule in rules:
        if any(plausible(m.group(1)) for m in rule.finditer(text)):
            return True
    return False

tracked = names(rg("ls-files", "-z"))
untracked = names(rg("ls-files", "--others", "--exclude-standard", "-z"))
try:
    history = names(rg("log", "--all", "--format=", "--name-only", "-z"))
except subprocess.CalledProcessError:
    history = set()
findings = set()
unchecked = set()
for f in sorted(tracked | untracked):
    if sensitive(f):
        findings.add((f, "ruta sensible no ignorada o ya rastreada"))
        continue
    # Check actual index AND working copy; stages can differ.
    if f.endswith("auditar_git_ea3.py"):
        continue
    p = root / f
    blobs = []
    try:
        if p.is_file() and not p.is_symlink():
            if p.stat().st_size > 4_000_000:
                unchecked.add(f)
            else:
                blobs.append(p.read_bytes())
        elif p.is_symlink():
            unchecked.add(f)
        if f in tracked:
            try:
                size=int(rg("cat-file","-s",":"+f))
                if size <= 4_000_000:
                    blobs.append(rg("show",":"+f))
                else:
                    unchecked.add(f)
            except (ValueError, subprocess.CalledProcessError):
                unchecked.add(f)
    except OSError:
        unchecked.add(f)
    for blob in blobs:
        result = suspect(blob)
        if result is True:
            findings.add((f, "posible valor sensible en índice o archivo; revisar localmente"))
        elif result is None:
            unchecked.add(f)
for f in history:
    f=f.strip("\n")
    if sensitive(f):
        findings.add((f, "ruta sensible presente en algún commit; revisar y no publicar aún"))
print("AUDITORÍA GIT SMARTPOS EA3 (solo lectura)")
print("Archivos rastreados:",len(tracked), "| no rastreados y no ignorados:",len(untracked))
print("Rutas históricas revisadas:",len(history))
for f,reason in sorted(findings):
    print("REVISAR:",f,"—",reason)
if unchecked:
    print("Archivos binarios/grandes/no leídos:",len(unchecked),"— requieren revisión manual.")
print("Coincidencias orientativas:",len(findings))
print("No se inspecciona el contenido de todos los commits antiguos ni se garantiza ausencia de secretos.")
if findings:
    print("Detén la publicación hasta revisar los hallazgos; no compartas valores secretos.")
    raise SystemExit(2)
print("Sin coincidencias bajo estas reglas; aún requiere revisión manual.")
