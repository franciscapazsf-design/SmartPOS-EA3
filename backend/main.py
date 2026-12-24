from app.c2c116.api import router as comandos_c2c, avisos as avisos_c2c
from app.c2c116.informes import router as informes_c2c
from app.routers.simulacion_rf08 import router as simulacion_rf08_router

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers.productos import router as productos_router
from app.routers.inventario import router as inventario_router
from app.routers.ventas import router as ventas_router
from app.routers.pagos import router as pagos_router
from app.routers.evidencias_validacion import router as evidencias_validacion_router
from app.routers.integracion_getnet import router as integracion_getnet_router
from app.routers.perfiles_getnet import router as perfiles_getnet_router

app = FastAPI(
    title="SmartPOS API",
    description="Sistema web de ventas, inventario y pagos Getnet C2C",
    version="0.4.0"
)



# Permitir comunicación con el frontend React
# Exclusivamente desde nuestro entorno local.

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5175",
        "http://127.0.0.1:5175",
    ],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)


# Routers existentes
app.include_router(productos_router)
app.include_router(inventario_router)
app.include_router(ventas_router)
app.include_router(pagos_router)
app.include_router(simulacion_rf08_router)

# EA3: registro de evidencias e historial
app.include_router(evidencias_validacion_router)
app.include_router(integracion_getnet_router)
app.include_router(perfiles_getnet_router)
app.include_router(comandos_c2c)
app.include_router(avisos_c2c)
app.include_router(informes_c2c)


@app.get("/")
def inicio():
    return {
        "proyecto": "SmartPOS",
        "mensaje": "Bienvenido a SmartPOS",
        "estado": "Operativo"
    }


@app.get("/health")
def health():
    return {
        "status": "OK",
        "servicio": "SmartPOS Backend"
    }
