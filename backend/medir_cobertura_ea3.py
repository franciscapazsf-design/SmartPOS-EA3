"""Medición de líneas ejecutables de la lógica de SmartPOS.
Ejecutar desde backend, con DATABASE_URL de ensayo y dependencias de las pruebas.
La suite test_c2c116.py exige smartpos_test_db e intercepta HTTP de Getnet.
"""
from pathlib import Path
import json, sys, threading, trace, unittest

backend = Path.cwd().resolve()
if not (backend/'tests'/'test_c2c116.py').is_file():
    raise SystemExit('Ejecuta el script desde backend, con tests/test_c2c116.py disponible.')
sys.path.insert(0, str(backend))
root = backend / 'app'
# Todos los módulos de servicios preexistentes y todos los del componente C2C actual
# salvo archivos __init__. Separar el componente de lógica del simulador, API y ORM.
grupos = {
    'logica_c2c': [root / 'c2c116' / (m + '.py') for m in ('manual','entorno','preparar','servicio','respuestas','cierre_comercial','informes')],
    'infraestructura_c2c': [root / 'c2c116' / (m + '.py') for m in ('api','modelo','simulador')],
    'servicios_previos': sorted(p for p in (root/'services').glob('*.py') if p.name != '__init__.py'),
}
lineas = {str(p): set() for ps in grupos.values() for p in ps}
def local(frame, event, arg):
    if event == 'line':
        lineas[frame.f_code.co_filename].add(frame.f_lineno)
    return local
def global_(frame,event,arg):
    if event == 'call' and frame.f_code.co_filename in lineas:
        return local
    return None
threading.settrace(global_)
sys.settrace(global_)
try:
    suite=unittest.defaultTestLoader.discover('tests',pattern='test_c2c116.py')
    resultado=unittest.TextTestRunner(verbosity=1).run(suite)
finally:
    sys.settrace(None)
    threading.settrace(None)
reporte={'pruebas':resultado.testsRun,'errores':len(resultado.errors),'fallos':len(resultado.failures),'omitidas':len(resultado.skipped),'metodo':'Eventos line de sys.settrace y threading.settrace; denominador de líneas ejecutables del módulo estándar trace de Python; sin cobertura de ramas.', 'python':sys.version.split()[0], 'grupos':{}}
for grupo, archivos in grupos.items():
    detalle=[]
    for p in archivos:
        ejecutables=set(trace._find_executable_linenos(str(p)))
        cubiertas=ejecutables & lineas[str(p)]
        detalle.append({'archivo':str(p.relative_to(backend)), 'ejecutables':len(ejecutables),'cubiertas':len(cubiertas),'faltantes':len(ejecutables-cubiertas),'porcentaje':round(100*len(cubiertas)/len(ejecutables),2) if ejecutables else None})
    total=sum(x['ejecutables'] for x in detalle); cub=sum(x['cubiertas'] for x in detalle)
    reporte['grupos'][grupo]={'ejecutables':total,'cubiertas':cub,'porcentaje':round(100*cub/total,2),'archivos':detalle}
print(json.dumps(reporte,ensure_ascii=False,indent=2))
sys.exit(not resultado.wasSuccessful())
