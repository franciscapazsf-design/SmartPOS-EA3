"""Integración en smartpos_test_db con esquema temporal y Getnet simulado."""

import json
import os
import unittest
from contextlib import ExitStack
from unittest.mock import patch
from uuid import uuid4

import httpx
from app.c2c116 import entorno, servicio
from app.c2c116.manual import OPS, Regla, parametros, validar_impresion
from app.c2c116.modelo import Registro
from app.c2c116.respuestas import interpretar
from app.c2c116.simulador import Simulador
from app.database import Base, engine, get_db
from app.models.evidencia_validacion import EvidenciaValidacion
from app.models.intento_pago import IntentoPago
from app.models.venta import Venta
from app.routers import perfiles_getnet as perfiles
from fastapi.testclient import TestClient
from main import app
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

ORIGEN = {"Origin": "http://localhost:5173"}
BASE = "/integracion-getnet/comandos"
EV = "/evidencias-validacion"
LINEA = dict(printSeq=1, type="text", encode="", data="Ensayo", align="left")
CASOS = [
    ("version", None, "version", {}, "DISPONIBLE"),
    ("auth", None, "postxs/auth", {}, "AUTENTICADO"),
    ("todos", None, "posdata", {}, "LISTADO"),
    ("sucursal", None, "posdata", {"idsucursal": 1}, "LISTADO"),
    ("poll", 106, "postxs/poll", {}, "CONECTADO"),
    ("sale", 100, "postxs/sale", dict(intento=1, amount=1000), "APROBADA_POS"),
    ("refund", 102, "postxs/refund", dict(operationId=1), "ANULADA"),
    ("close", 103, "postxs/close", {}, "CERRADO"),
    ("details", 105, "postxs/details", {}, "DETALLE"),
    (
        "return",
        108,
        "postxs/return",
        dict(authorizationCode="PRUEBA", amount=1000),
        "DEVUELTA",
    ),
    ("duplicate", 109, "postxs/duplicate", dict(operationId=0), "DUPLICADO"),
    ("bioauth", 121, "postxs/bioauth", dict(authType=1), "VALIDADA"),
    ("c2cmode", 129, "postxs/c2cmode", dict(c2cMode=False), "MODO_CONFIRMADO"),
    ("printservice", 117, "postxs/printservice", dict(details=[LINEA]), "IMPRESA"),
    ("cloud", None, "postxs/1", dict(idPosTxs=1), "CONSULTADA"),
    ("get_transaction", 99, "postxs/get_transaction", dict(idPosTxs=1), "CONSULTADA"),
]


class Integracion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.motor = create_engine(engine.url.set(database="smartpos_test_db"))
        if cls.motor.dialect.name != "postgresql":
            raise RuntimeError("Se requiere smartpos_test_db en PostgreSQL.")
        cls.addClassCleanup(cls.motor.dispose)

    def setUp(self):
        s = ExitStack()
        self.addCleanup(s.close)
        cn = s.enter_context(self.motor.connect())
        self.assertEqual(
            cn.execute(text("SELECT current_database()")).scalar_one(),
            "smartpos_test_db",
        )
        cn.rollback()
        s.callback(cn.begin().rollback)
        schema = "prueba_c2c_" + uuid4().hex
        cn.execute(text("CREATE SCHEMA " + schema))
        cn.execute(text("SET LOCAL search_path TO " + schema))
        Base.metadata.create_all(cn, checkfirst=False)
        self.db = s.enter_context(
            Session(
                bind=cn,
                join_transaction_mode="create_savepoint",
                autoflush=False,
                expire_on_commit=False,
            )
        )
        s.enter_context(patch.dict(app.dependency_overrides, {get_db: lambda: self.db}))
        s.enter_context(
            patch.dict(
                os.environ,
                {
                    "SMARTPOS_C2C_MODO": "SIMULADO",
                    "GETNET_BASE_URL": entorno.UAT,
                    "GETNET_UAT_BASE_URL_AUTORIZADA": entorno.UAT,
                    "GETNET_CLIENT_ID": "ID-FICTICIO",
                    "GETNET_CLIENT_SECRET": "SECRETO-FICTICIO",
                    "GETNET_ID_TERMINAL": "80000001",
                    "GETNET_ID_SUCURSAL": "1",
                    "GETNET_SERIAL_NUMBER": "DEMO00000001",
                    "SMARTPOS_WEBHOOK_BASE": "https://demo.invalid",
                    "SMARTPOS_WEBHOOK_TOKEN": "x" * 40,
                },
            )
        )
        self.sim = Simulador()
        for modulo in (entorno, servicio):
            s.enter_context(patch.object(modulo, "simulador", self.sim))
        s.enter_context(patch.object(perfiles, "perfiles", {}))
        self.enviados = []
        self.interceptar = None

        def manejar(req):
            self.enviados.append(req)
            if self.interceptar and not req.url.path.endswith("/auth"):
                return self.interceptar(req)
            return httpx.Response(200, json=self.sim.respuesta(req, "normal"))

        s.enter_context(
            patch.object(
                httpx,
                "HTTPTransport",
                side_effect=lambda **kw: httpx.MockTransport(manejar),
            )
        )
        self.client = s.enter_context(TestClient(app, base_url="http://localhost:8000"))
        self.panel = self.client.get(BASE + "/panel").json()

    def uat(self):
        os.environ["SMARTPOS_C2C_MODO"] = "UAT"
        r = self.client.post(
            "/integracion-getnet/perfil",
            headers=ORIGEN,
            json=dict(
                conservar_credenciales=True,
                id_terminal="80000001",
                id_sucursal="1",
                serial_number="DEMO00000001",
            ),
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.panel = self.client.get(BASE + "/panel").json()

    def pedir(self, clave, v=None, **extra):
        d = dict(
            folio=str(uuid4()),
            sesion=self.panel["sesion"],
            valores=v or {},
            confirmacion=self.panel["origen"] + " " + str(OPS[clave].numero or clave),
            motivo="Prueba de consulta",
        )
        return self.client.post(BASE + "/ejecutar/" + clave, headers=ORIGEN, json={**d, **extra})

    def ok(self, *args, **kwargs):
        r = self.pedir(*args, **kwargs)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def crear(self):
        venta = Venta(total=1000, estado="PENDIENTE")
        self.db.add(venta)
        self.db.commit()
        r = self.client.post(
            BASE + "/intentos",
            headers=ORIGEN,
            json={"sesion": self.panel["sesion"], "venta": venta.id},
        )
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["intento"]

    def test_preparar_venta_sin_salida(self):
        from app.models.producto import Producto

        self.uat()
        p = Producto(sku="VENTA", nombre="Venta prueba", precio=900, stock_actual=4)
        self.db.add(p)
        self.db.commit()
        args = dict(sesion=self.panel["sesion"], producto=p.id, cantidad=2)
        r = self.client.post(BASE + "/intentos", headers=ORIGEN, json=args)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["monto"], 1800)
        self.assertEqual(self.db.get(IntentoPago, r.json()["intento"]).estado, "CREADO")
        self.db.refresh(p)
        self.assertEqual(p.stock_actual, 4)
        self.assertFalse(self.enviados)
        args["cantidad"] = 5
        self.assertEqual(
            self.client.post(BASE + "/intentos", headers=ORIGEN, json=args).status_code,
            400,
        )
        self.assertEqual(len(self.db.scalars(select(Venta)).all()), 1)

    def test_venta_una_vez(self):
        self.uat()
        i = self.crear()
        v = dict(intento=i, amount=1000)
        self.assertEqual(self.pedir("sale", dict(intento=i, amount=99)).status_code, 409)
        r = self.ok("sale", v)
        self.assertEqual(r["resultado"]["estado"], "APROBADA_POS")
        self.assertEqual(self.pedir("sale", v).status_code, 409)
        ventas = [req for req in self.enviados if req.url.path.endswith("/sale")]
        self.assertEqual(len(ventas), 1)
        self.assertEqual(json.loads(ventas[0].content)["ticketNumber"], "SMARTPOS-1-1")
        self.db.expire_all()
        self.assertEqual(self.db.get(Venta, 1).estado, "PENDIENTE")
        self.assertEqual(
            self.db.get(IntentoPago, i).id_transaccion_getnet,
            r["resultado"]["idPosTxs"],
        )
        consulta = self.ok("cloud", {"idPosTxs": r["resultado"]["idPosTxs"]})
        self.assertEqual(consulta["resultado"]["estado"], "CONSULTA_VERIFICADA")
        self.assertTrue(consulta["resultado"]["referenciaValidada"])
        self.db.expire_all()
        self.assertEqual(self.db.get(Registro, r["folio"]).resumen, r["resultado"])
        self.assertEqual(self.db.get(Venta, 1).estado, "PENDIENTE")
        self.assertEqual(len([req for req in self.enviados if req.url.path.endswith("/sale")]), 1)

    def test_detalle_recupera_venta_aprobada_sin_reenvio(self):
        self.uat()
        i = self.crear()
        v = dict(intento=i, amount=1000)
        original = self.ok("sale", v)
        tx = original["resultado"]["idPosTxs"]
        # Una venta guardada antes de esta actualización carece de detalle técnico.
        previo = self.db.get(Registro, original["folio"])
        original["resultado"].pop("respuestaTecnica", None)
        previo.resumen = dict(original["resultado"])
        self.db.commit()
        self.sim.cloud[int(tx)].pop("paymentMethod", None)
        self.sim.cloud[int(tx)].update({
            "AuthorizationCode": "XZ123456",
            "ResponseMessage ": "Aprobado",
            "SharesNumber": 3, "SharesAmount": 333,
            "CardType": "CR", "CardBrand": "AX", "PaymentMethod": 1,
            "RealDate": "2026-12-22 23:01:00",
            "AccountNumber": "CUENTA-RESERVADA",
            "TransToken": "TOKEN-RESERVADO",
            "Last4Digits": 1234, "ExpiryDate": "0828", "Bin": "12345678",
            "RutRead": "12345678-9", "PAN": "PANTEST", "Extra": "PRIVADO",
        })
        q = self.ok("cloud", dict(idPosTxs=tx))
        self.assertEqual(q["resultado"]["estado"], "CONSULTA_VERIFICADA")
        self.assertEqual(q["resultado"]["respuestaTecnica"]["AuthorizationCode"], "XZ123456")
        self.assertEqual(q["resultado"]["respuestaTecnica"]["Ticket"], original["ticket"])
        self.assertEqual(q["resultado"]["respuestaTecnica"]["ResponseMessage"], "Aprobado")
        self.assertEqual(q["resultado"]["respuestaTecnica"]["PaymentMethod"], 1)
        self.assertEqual(q["resultado"]["medio"], "Getnet")
        self.assertEqual(q["resultado"]["respuestaTecnica"]["SharesAmount"], 333)
        self.assertEqual(q["resultado"]["respuestaTecnica"]["CardBrand"], "AX")
        self.assertEqual(q["resultado"]["respuestaTecnica"]["RealDate"], "2026-12-22 23:01:00")
        self.db.expire_all()
        guardados = str([x.publico() for x in self.db.scalars(select(Registro))])
        for reservado in ("CUENTA-RESERVADA", "TOKEN-RESERVADO", "ExpiryDate", "Last4Digits", "12345678-9", "PANTEST", "PRIVADO"):
            self.assertNotIn(reservado, guardados)
        # Se puede inspeccionar también desde el POS sin repetir la venta.
        self.assertEqual(self.ok("get_transaction", dict(idPosTxs=tx))["resultado"]["estado"], "CONSULTA_VERIFICADA")
        self.assertEqual(self.ok("cloud", dict(idPosTxs=tx))["resultado"]["estado"], "CONSULTA_VERIFICADA")
        self.assertEqual(self.pedir("sale", v).status_code, 409)
        self.assertEqual(len([req for req in self.enviados if req.url.path.endswith("/sale")]), 1)
        self.db.expire_all()
        self.assertEqual(self.db.get(Registro, original["folio"]).resumen, original["resultado"])
        self.assertEqual(self.db.get(IntentoPago, i).estado, "VERIFICACION_PENDIENTE")

    def test_consulta_resuelta_con_respuesta_contradictoria(self):
        self.uat()
        i = self.crear()
        original = self.ok("sale", dict(intento=i, amount=1000))
        tx = original["resultado"]["idPosTxs"]
        r = self.sim.cloud[int(tx)]
        for campo, valor in (
            ("amount", 999), ("ticket", "OTRA"), ("operationId", 999),
            ("responseCode", 5), ("functionCode", 102),
        ):
            anterior = r[campo]
            r[campo] = valor
            q = self.ok("cloud", dict(idPosTxs=tx))
            self.assertEqual(q["resultado"]["estado"], "INCONSISTENTE")
            self.assertNotIn("AuthorizationCode", q["resultado"].get("respuestaTecnica", {}))
            r[campo] = anterior
        self.db.expire_all()
        self.assertEqual(self.db.get(Registro, original["folio"]).resumen, original["resultado"])
        self.assertEqual(self.db.get(IntentoPago, i).estado, "VERIFICACION_PENDIENTE")
        self.assertEqual(self.db.get(Venta, 1).estado, "PENDIENTE")

    def producto_venta(self, stock=5):
        from app.models.producto import Producto
        p = Producto(sku="CIERRE", nombre="Producto cierre UAT", precio=1900, stock_actual=stock)
        self.db.add(p)
        self.db.commit()
        r = self.client.post(
            BASE + "/intentos", headers=ORIGEN,
            json=dict(sesion=self.panel["sesion"], producto=p.id, cantidad=1),
        )
        self.assertEqual(r.status_code, 200, r.text)
        return p.id, r.json()["venta"], r.json()["intento"]

    def confirmar_comercial(self, folio, **extra):
        return self.client.post(
            BASE + "/confirmar-venta", headers=ORIGEN,
            json=dict(folio=folio, sesion=self.panel["sesion"], selector="",
                      confirmacion="CONFIRMAR CIERRE UAT", **extra),
        )

    def comprobar_cierre(self, p, v, i, stock):
        from app.models.producto import Producto
        from app.models.movimiento_inventario import MovimientoInventario
        self.db.expire_all()
        self.assertEqual(self.db.get(Venta, v).estado, "PAGADA")
        self.assertEqual(self.db.get(IntentoPago, i).estado, "APROBADO")
        self.assertEqual(self.db.get(Producto, p).stock_actual, stock)
        m = self.db.scalars(select(MovimientoInventario).where(MovimientoInventario.venta_id == v)).all()
        self.assertEqual(len(m), 1)
        self.assertEqual((m[0].tipo, m[0].cantidad), ("SALIDA", 1))
        # Las rutas consumidas por Dashboard, Ventas, Reportes e inventario.
        self.assertTrue(any(x["id"] == v and x["estado"] == "PAGADA"
                            for x in self.client.get("/ventas/").json()))
        self.assertEqual(self.client.get(f"/pagos/intentos/{i}").json()["estado"], "APROBADO")

    def test_cierre_automatico_y_unico(self):
        self.uat()
        p, v, i = self.producto_venta()
        r = self.ok("sale", dict(intento=i, amount=1900))
        self.assertEqual(r["resultado"]["cierreComercial"]["estado"], "CONFIRMADA")
        self.comprobar_cierre(p, v, i, 4)
        previa = len(self.enviados)
        res = self.confirmar_comercial(r["folio"])
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["resultado"]["cierreComercial"]["estado"], "CONFIRMADA")
        self.assertEqual(len(self.enviados), previa)
        self.assertEqual(self.pedir("sale", dict(intento=i, amount=1900)).status_code, 409)
        self.comprobar_cierre(p, v, i, 4)

    def test_consulta_pos_99_con_id_nuevo_y_venta_pagada(self):
        self.uat()
        p, v, i = self.producto_venta()
        original = self.ok("sale", dict(intento=i, amount=1900))
        tx = original["resultado"]["idPosTxs"]
        nuevo_id = int(tx) + 699
        respuesta = dict(self.sim.cloud[int(tx)])

        def consultar(req):
            self.assertTrue(req.url.path.endswith("/get_transaction"))
            peticion = json.loads(req.content)
            self.assertEqual(str(peticion["idPosTxs"]), tx)
            self.assertEqual(peticion["command"], 99)
            return httpx.Response(200, json=dict(
                code=1, status="OK", data=dict(
                    idPosTxs=nuevo_id, customId=peticion["customId"],
                    response=respuesta)))
        self.interceptar = consultar
        q = self.ok("get_transaction", dict(idPosTxs=tx))["resultado"]
        self.assertEqual(q["estado"], "CONSULTA_VERIFICADA")
        self.assertTrue(q["referenciaValidada"])
        self.assertEqual(q["idConsultado"], tx)
        self.assertEqual(q["idSolicitudConsulta"], str(nuevo_id))
        self.assertEqual(q["monto"], 1900)
        self.assertEqual(q["operationId"], original["resultado"]["operationId"])
        self.assertEqual(q["respuestaTecnica"]["Ticket"], original["ticket"])
        self.comprobar_cierre(p, v, i, 4)
        self.assertEqual(self.db.get(Registro, original["folio"]).resumen, original["resultado"])
        self.assertEqual(len([req for req in self.enviados if req.url.path.endswith("/sale")]), 1)

    def test_consulta_pos_99_rechaza_datos_distintos(self):
        self.uat()
        p, v, i = self.producto_venta()
        original = self.ok("sale", dict(intento=i, amount=1900))
        tx = original["resultado"]["idPosTxs"]
        base = dict(self.sim.cloud[int(tx)])
        for cambio, correlacion in (
            ({"amount": 1901}, True),
            ({"ticket": "OTRO-TICKET"}, True),
            ({"operationId": 999999}, True),
            ({"functionCode": 102}, True),
            ({"responseCode": 5}, True),
            ({"idPosTxs": int(tx) + 1}, True),
            ({}, False),
        ):
            def consultar(req):
                peticion = json.loads(req.content)
                return httpx.Response(200, json=dict(
                    code=1, status="OK", data=dict(
                        idPosTxs=int(tx) + 699,
                        customId=peticion["customId"] if correlacion else "OTRA-SOLICITUD",
                        response={**base, **cambio})))
            self.interceptar = consultar
            q = self.ok("get_transaction", dict(idPosTxs=tx))["resultado"]
            self.assertEqual(q["estado"], "INCONSISTENTE", cambio)
            self.assertNotIn("AuthorizationCode", q.get("respuestaTecnica", {}))
        self.comprobar_cierre(p, v, i, 4)
        self.assertEqual(self.db.get(Registro, original["folio"]).resumen, original["resultado"])
        self.assertEqual(len([req for req in self.enviados if req.url.path.endswith("/sale")]), 1)

    def test_cloud_con_id_distinto_sigue_bloqueado(self):
        self.uat()
        p, v, i = self.producto_venta()
        original = self.ok("sale", dict(intento=i, amount=1900))
        tx = original["resultado"]["idPosTxs"]
        def consultar(req):
            self.assertEqual(req.method, "GET")
            return httpx.Response(200, json=dict(
                code=1, status="OK", data=dict(
                    idPosTxs=int(tx) + 699, response=self.sim.cloud[int(tx)])))
        self.interceptar = consultar
        q = self.ok("cloud", dict(idPosTxs=tx))["resultado"]
        self.assertEqual(q["estado"], "INCONSISTENTE")
        self.comprobar_cierre(p, v, i, 4)

    def test_cierre_postergado_y_recuperacion_venta_previa(self):
        self.uat()
        p, v, i = self.producto_venta()
        def pendiente(req):
            if req.method == "GET":
                return httpx.Response(200, json=dict(code=2, status="OK", data=None))
            return httpx.Response(200, json=self.sim.respuesta(req,"normal"))
        self.interceptar = pendiente
        r = self.ok("sale", dict(intento=i, amount=1900))
        self.assertEqual(r["resultado"]["estado"], "APROBADA_POS")
        self.assertEqual(r["resultado"]["cierreComercial"]["estado"], "PENDIENTE")
        from app.models.producto import Producto
        self.db.expire_all()
        self.assertEqual(self.db.get(Producto,p).stock_actual,5)
        self.assertEqual(self.db.get(Venta,v).estado,"PENDIENTE")
        # Simula una venta registrada antes de la actualización.
        fila = self.db.get(Registro,r["folio"])
        fila.resumen = {k: x for k,x in fila.resumen.items() if k not in ("cierreComercial","respuestaTecnica")}
        self.db.commit()
        self.interceptar = None
        q = self.confirmar_comercial(r["folio"])
        self.assertEqual(q.status_code,200,q.text)
        self.assertEqual(q.json()["resultado"]["cierreComercial"]["estado"],"CONFIRMADA")
        self.comprobar_cierre(p,v,i,4)
        self.assertEqual(len([req for req in self.enviados if req.url.path.endswith("/sale")]),1)

    def test_cierre_rechaza_discrepancia_e_identidad(self):
        self.uat()
        p,v,i=self.producto_venta()
        def pendiente(req):
            if req.method == "GET":
                return httpx.Response(200,json=dict(code=2,status="OK",data=None))
            return httpx.Response(200,json=self.sim.respuesta(req,"normal"))
        self.interceptar=pendiente
        res=self.ok("sale",dict(intento=i,amount=1900))
        tx=int(res["resultado"]["idPosTxs"])
        from app.models.producto import Producto
        for campo,valor in (("amount",100),("ticket","OTRO"),("operationId",99999),
                             ("responseCode",5),("terminalId","OTRO"),("customId","OTRO"),("idPosTxs","99999")):
            def discordante(req):
                return httpx.Response(200,json=dict(code=1,status="OK",data={**self.sim.cloud[tx],campo:valor}))
            self.interceptar=discordante
            q=self.confirmar_comercial(res["folio"])
            self.assertEqual(q.status_code,200,q.text)
            self.assertEqual(q.json()["resultado"]["cierreComercial"]["estado"],"PENDIENTE")
            self.db.expire_all()
            self.assertEqual(self.db.get(Venta,v).estado,"PENDIENTE")
            self.assertEqual(self.db.get(Producto,p).stock_actual,5)
        # No aceptamos confirmación con la selección de otro terminal.
        self.interceptar=None
        sel=self.ok("todos")["terminales"][1]["selector"]
        q=self.client.post(BASE+"/confirmar-venta",headers=ORIGEN,
                           json=dict(folio=res["folio"],sesion=self.panel["sesion"],
                                     selector=sel,confirmacion="CONFIRMAR CIERRE UAT"))
        self.assertEqual(q.status_code,409)
        self.assertEqual(self.db.get(Venta,v).estado,"PENDIENTE")

    def test_cierre_stock_insuficiente_no_reenvio(self):
        self.uat()
        p,v,i=self.producto_venta()
        from app.models.producto import Producto
        from app.models.movimiento_inventario import MovimientoInventario
        self.db.get(Producto,p).stock_actual=0
        self.db.commit()
        r=self.ok("sale",dict(intento=i,amount=1900))
        self.assertEqual(r["resultado"]["cierreComercial"]["estado"],"PENDIENTE")
        self.db.expire_all()
        self.assertEqual(self.db.get(Venta,v).estado,"PENDIENTE")
        self.assertEqual(self.db.get(Producto,p).stock_actual,0)
        self.assertFalse(self.db.scalars(select(MovimientoInventario).where(MovimientoInventario.venta_id==v)).all())
        self.assertEqual(len([req for req in self.enviados if req.url.path.endswith("/sale")]),1)

    def test_rechazo_uat_no_descontar_stock(self):
        self.uat()
        p,v,i=self.producto_venta()
        self.interceptar=lambda req: httpx.Response(200,json=self.sim.respuesta(req,"rechazo"))
        r=self.ok("sale",dict(intento=i,amount=1900))
        self.assertEqual(r["resultado"]["estado"],"RECHAZADA_POS")
        self.assertNotIn("cierreComercial",r["resultado"])
        self.assertFalse(any(req.method=="GET" for req in self.enviados))
        from app.models.producto import Producto
        self.db.expire_all()
        self.assertEqual(self.db.get(Producto,p).stock_actual,5)
        self.assertEqual(self.db.get(Venta,v).estado,"PENDIENTE")
        self.assertEqual(self.confirmar_comercial(r["folio"]).status_code,409)

    def test_cierre_mantiene_pendiente_con_reversion_posterior(self):
        self.uat()
        p,v,i=self.producto_venta()
        def pendiente(req):
            if req.method=="GET":
                return httpx.Response(200,json=dict(code=2,status="OK",data=None))
            return httpx.Response(200,json=self.sim.respuesta(req,"normal"))
        self.interceptar=pendiente
        r=self.ok("sale",dict(intento=i,amount=1900))
        self.interceptar=None
        self.ok("refund",dict(operationId=r["resultado"]["operationId"]))
        q=self.confirmar_comercial(r["folio"])
        self.assertEqual(q.status_code,200,q.text)
        self.assertEqual(q.json()["resultado"]["cierreComercial"]["estado"],"PENDIENTE")
        self.db.expire_all()
        self.assertEqual(self.db.get(Venta,v).estado,"PENDIENTE")

    def test_timeout_sin_reenvio(self):
        self.uat()
        i = self.crear()
        self.interceptar = lambda req: (_ for _ in ()).throw(httpx.ReadTimeout("PRIVADO"))
        r = self.ok("sale", dict(intento=i, amount=1000))
        self.assertEqual(r["resultado"]["estado"], "INCIERTO")
        self.assertNotIn("PRIVADO", str(r))
        self.assertEqual(self.pedir("close").status_code, 409)
        self.db.expire_all()
        self.assertEqual(self.db.get(IntentoPago, i).estado, "VERIFICACION_PENDIENTE")
        self.assertEqual(len([req for req in self.enviados if req.url.path.endswith("/sale")]), 1)

    def test_incierto_y_recuperacion(self):
        r = self.ok("sale", dict(intento=4, amount=1234), escenario="incierto")["resultado"]
        self.assertEqual(r["estado"], "EN_PROCESO")
        self.assertEqual(self.pedir("close").status_code, 409)
        s = self.ok("cloud", {"idPosTxs": r["idPosTxs"]})["resultado"]
        self.assertEqual(s["estado"], "RECUPERADA_POS")
        self.assertTrue(s["referenciaValidada"])
        self.assertEqual(self.ok("close")["resultado"]["estado"], "CERRADO")
        self.assertEqual(
            self.ok("get_transaction", dict(idPosTxs=1))["resultado"]["estado"],
            "NO_ENCONTRADA",
        )

    def test_rechazo(self):
        r = self.ok("sale", dict(intento=1, amount=999), escenario="rechazo")
        self.assertEqual(r["resultado"]["estado"], "RECHAZADA_POS")
        self.assertFalse(self.enviados)
        self.assertIsNone(self.db.scalar(select(IntentoPago)))

    def test_terminal_y_vencimiento(self):
        self.uat()
        s = self.ok("todos")["terminales"][1]["selector"]
        self.ok("poll", selector=s)
        self.assertEqual(json.loads(self.enviados[-1].content)["idSucursal"], 2)
        self.client.cookies.clear()
        self.assertEqual(self.pedir("poll", selector=s).status_code, 409)

    def test_filtro_vacio(self):
        self.assertEqual(self.ok("sucursal", dict(idsucursal=888))["terminales"], [])

    def test_url_sesion_y_origen(self):
        self.uat()
        self.assertEqual(self.pedir("poll", sesion="otra").status_code, 409)
        self.assertEqual(self.pedir("poll", dict(base_url="https://otra.invalid")).status_code, 409)
        self.assertEqual(
            self.client.post(
                BASE + "/ejecutar/close",
                json={},
                headers={"Origin": "https://otra.invalid"},
            ).status_code,
            403,
        )
        os.environ["GETNET_BASE_URL"] = "https://otra.invalid"
        self.assertEqual(self.pedir("poll").status_code, 409)
        self.assertFalse(self.enviados)

    def test_folio_y_confirmacion(self):
        r = self.ok("poll")
        self.assertEqual(self.pedir("poll", folio=r["folio"]).status_code, 409)
        self.assertEqual(self.pedir("close", confirmacion="UAT 103").status_code, 409)
        self.assertEqual(self.pedir("poll", folio=None).status_code, 409)

    def test_async_local(self):
        r = self.ok("poll", asincrono=True)
        self.assertEqual(r["resultado"]["estado"], "ENVIADA")
        self.assertEqual(r["aviso"]["estado"], "CONECTADO")

    def test_webhook_con_duplicado(self):
        self.uat()
        r = self.ok("poll", asincrono=True)
        aviso = self.sim.avisos[int(r["resultado"]["idPosTxs"])]
        path = BASE + "/aviso/"
        self.assertEqual(self.client.post(path + "otro", json=aviso).status_code, 404)
        for repetido in (False, True):
            res = self.client.post(path + "x" * 40, json=aviso)
            self.assertEqual(res.json(), {"recibido": True, "repetido": repetido})
        aviso["data"]["response"]["connected"] = False
        self.assertEqual(self.client.post(path + "x" * 40, json=aviso).status_code, 409)

    def test_modos_y_detalle(self):
        self.assertTrue(self.ok("c2cmode", dict(c2cMode=True))["resultado"]["desatendido"])
        self.assertFalse(self.ok("c2cmode", dict(c2cMode=False))["resultado"]["desatendido"])
        self.assertTrue(self.ok("details")["resultado"]["ventas"])
        self.assertNotIn("ventas", self.ok("close", dict(printOnPos=True))["resultado"])

    def test_datos_reservados(self):
        self.uat()
        self.ok("bioauth", {"authType": 0, "rutToValidate": "12345678-9"})
        self.ok("return", {"authorizationCode": "RESERVADO", "amount": 500})
        self.assertEqual(
            self.pedir("return", {"authorizationCode": "RESERVADO", "amount": 500}).status_code,
            409,
        )
        historial = self.client.get(BASE + "/panel").text
        guardado = str([i.__dict__ for i in self.db.scalars(select(Registro))])
        for valor in (
            "12345678-9",
            "RESERVADO",
            "ID-FICTICIO",
            "SECRETO-FICTICIO",
            "solo-simulacion",
            "DEMO00000001",
        ):
            self.assertNotIn(valor, historial + guardado)

    def test_ficha_recuperable(self):
        r = self.ok("sale", dict(intento=1, amount=1990), escenario="incierto")
        self.assertEqual(r["monto_solicitado"], 1990)
        self.assertTrue(r["ticket"].startswith("SIM-"))
        self.assertIn("+00:00", r["fecha"])
        movimiento = self.ok("refund", dict(operationId=13))
        self.assertEqual(movimiento["operacion_solicitada"], 13)
        devolucion = self.ok("return", dict(authorizationCode="INTERNO", amount=1270))
        self.assertNotIn("INTERNO", str(devolucion))
        self.assertEqual(devolucion["monto_solicitado"], 1270)
        previas = self.client.get(BASE + "/panel").json()["historial"]
        self.assertEqual(next(x for x in previas if x["folio"] == r["folio"]), r)

    def test_evidencias_indicadores_y_matriz(self):
        self.uat()
        i = self.crear()
        intento = self.db.get(IntentoPago, i)
        intento.estado = "VERIFICACION_PENDIENTE"
        intento.ticket_number = "CASO"
        intento.id_transaccion_getnet = "456"
        self.db.commit()

        def matriz():
            return {f["codigo"]: f for f in self.client.get(EV + "/matriz/escenarios").json()}

        self.assertEqual(matriz()["coincide"]["estado"], "DISPONIBLE")
        self.assertEqual(matriz()["duplicado"]["respaldo"], "EA2 - TC07")
        for n in range(51):
            self.db.add(
                EvidenciaValidacion(
                    intento_id=i,
                    escenario="coincide",
                    resultado="COINCIDENCIA_SIMULADA",
                    origen="SIMULADO",
                    referencia_evidencia="MANUAL-" + str(n),
                )
            )
        self.db.commit()
        self.assertEqual(matriz()["coincide"]["ejecuciones_registradas"], 0)
        for escenario in ("coincide", "monto_distinto", "ticket_distinto"):
            res = self.client.post(
                EV + "/simulacion-rf08",
                json={"intento_id": i, "motivo": "Ensayo", "escenario": escenario},
            )
            self.assertEqual(res.status_code, 201, res.text)
        self.assertEqual(matriz()["coincide"]["ejecuciones_registradas"], 1)
        self.assertEqual(len(self.client.get(EV + "?limite=50").json()), 50)
        datos = self.client.get(EV + "/resumen/indicadores").json()
        self.assertEqual(datos["total_evidencias"], 54)
        self.assertEqual(datos["escenarios_distintos"], 3)
        self.assertEqual(datos["por_origen"], {"SIMULADO": 54})


def caso(clave, numero, ruta, datos, estado):
    def test(self):
        self.uat()
        if clave == "sale":
            self.crear()
        r = self.ok(clave, datos)
        self.assertEqual(r["resultado"]["estado"], estado)
        if clave == "sale":
            # Además del SALE, el cierre comercial consulta Cloud por GET.
            req = next(x for x in self.enviados if x.url.path == "/api/" + ruta)
            self.assertEqual(self.enviados[-1].method, "GET")
            self.assertEqual(self.enviados[-1].url.path, "/api/postxs/" + r["resultado"]["idPosTxs"])
        else:
            req = self.enviados[-1]
        self.assertEqual(req.url.path, "/api/" + ruta)
        self.assertEqual(req.method, "POST" if numero or clave == "auth" else "GET")
        if numero:
            cuerpo = json.loads(req.content)
            self.assertEqual(cuerpo["command"], numero)
            self.assertIn("idTerminal", cuerpo)
            self.assertNotIn("intento", cuerpo)
        if clave == "sucursal":
            self.assertEqual(req.url.params.get("idsucursal"), "1")
        if clave not in ("auth", "version"):
            self.assertEqual(req.headers["authorization"], "Bearer solo-simulacion")
        if clave == "auth":
            self.assertIn("application/x-www-form-urlencoded", req.headers["content-type"])
        self.assertNotIn("solo-simulacion", str(r))

    return test


for args in CASOS:
    setattr(Integracion, "test_contrato_" + args[0], caso(*args))


class Reglas(unittest.TestCase):
    def test_variantes(self):
        r = interpretar(
            "poll",
            dict(
                code=1,
                status="OK",
                data=dict(
                    response={
                        "FunctionCode": 106,
                        "ResponseCode ": 0,
                        "Connected": True,
                    }
                ),
            ),
            {},
        )
        self.assertEqual(r["estado"], "CONECTADO")
        r = interpretar("cloud", dict(code=2, status="OK", data=None), {"idPosTxs": 17})
        self.assertEqual(r["estado"], "EN_PROCESO")
        with self.assertRaises(Regla):
            interpretar(
                "poll",
                dict(
                    code=1,
                    status="OK",
                    data={"functionCode": 106, "responseCode": 0, "ResponseCode": 5},
                ),
                {},
            )

    def test_detalle_venta_y_datos_opcionales(self):
        r = {
            "FunctionCode": 100, "ResponseCode ": 0, "ResponseMessage ": "Aprobado",
            "Ticket": "SMARTPOS-3-4", "AuthorizationCode": "A98765",
            "Amount": 1900, "OperationId": 1, "CardType": "DB",
            "AccountNumber": "CUENTA", "TransToken": "TOKEN", "RutRead": "RUT",
            "SharesNumber": 0, "PaymentMethod": 77,
        }
        env = dict(code=1, status="OK", data=dict(idPosTxs=1, response=r))
        esperado = dict(ticketNumber="SMARTPOS-3-4", montos=[1900])
        out = interpretar("sale", env, esperado)
        self.assertEqual(out["estado"], "APROBADA_POS")
        self.assertEqual(out["respuestaTecnica"]["AuthorizationCode"], "A98765")
        self.assertEqual(out["respuestaTecnica"]["SharesNumber"], 0)
        self.assertEqual(out["medio"], "Sin identificar (código 77)")
        self.assertNotIn("CardBrand", out["respuestaTecnica"])
        self.assertFalse(set(out["respuestaTecnica"]) & {"AccountNumber","TransToken","RutRead"})
        r["AuthorizationCode"] = "1234567890123456"
        r["ResponseMessage "] = "PAN 1234567890123456"
        r["SharesAmount"] = {"token": "PRIVADO"}
        safe = interpretar("sale", env, esperado)["respuestaTecnica"]
        self.assertNotIn("AuthorizationCode", safe)
        self.assertNotIn("ResponseMessage", safe)
        self.assertNotIn("SharesAmount", safe)
        r["AuthorizationCode"] = "A98765"
        r["Ticket"] = "OTRO"
        otro = interpretar("sale", env, esperado)
        self.assertEqual(otro["estado"], "INCONSISTENTE")
        self.assertNotIn("AuthorizationCode", otro["respuestaTecnica"])

    def test_solicitudes_invalidas(self):
        for clave, datos in [
            ("sale", dict(intento=1, amount=True)),
            ("sale", dict(intento=1, amount=5, employeeId=10000)),
            ("refund", dict(operationId=0)),
            ("return", dict(authorizationCode="X", amount=0)),
            ("cloud", dict(idPosTxs="-1")),
            ("poll", dict(command=102)),
            ("c2cmode", dict(c2cMode=1)),
            ("bioauth", dict(authType=2)),
            ("printservice", dict(details=[LINEA, LINEA])),
        ]:
            with self.subTest(clave=clave), self.assertRaises(Regla):
                parametros(clave, datos)

    def test_impresion(self):
        for tipo, cod, dato in [
            ("barcode", "ean13", "7891234567895"),
            ("printcode", "pdf417", "TEXTO"),
            ("printcode", "qr", "TEXTO"),
            ("array", "", [{"item0": "OK"}]),
        ]:
            self.assertTrue(validar_impresion([dict(LINEA, type=tipo, encode=cod, data=dato)]))
        for linea in [
            dict(LINEA, align="N"),
            dict(LINEA, encode="qr"),
            dict(LINEA, type="array"),
            dict(LINEA, type="barcode", encode="ean13", data="ABC"),
        ]:
            with self.assertRaises(Regla):
                validar_impresion([linea])

    def test_respuesta_discordante(self):
        for clave, esperado in [
            ("cloud", dict(idPosTxs=1, ticket="A", montos=[3500])),
            ("get_transaction", dict(idPosTxs=1, ticket="B", montos=[4000])),
        ]:
            r = interpretar(
                clave,
                dict(
                    code=1,
                    status="OK",
                    data=dict(
                        functionCode=100,
                        responseCode=0,
                        amount=3500,
                        ticket="B",
                        operationId=1,
                    ),
                ),
                esperado,
            )
            self.assertEqual(r["estado"], "INCONSISTENTE")


def caso_webhook(clave, numero, ruta, datos, estado):
    def test(self):
        self.uat()
        if clave == "sale":
            self.crear()
        recibido = self.ok(clave, datos, asincrono=True)
        self.assertEqual(recibido["resultado"]["estado"], "ENVIADA")
        tx = int(recibido["resultado"]["idPosTxs"])
        aviso = self.sim.avisos[tx]
        r = self.client.post(BASE + "/aviso/" + "x" * 40, json=aviso)
        self.assertEqual(r.status_code, 200, r.text)
        item = self.client.get(BASE + "/panel").json()["historial"][0]
        self.assertEqual(item["aviso"]["estado"], estado)
        self.assertEqual(item["resultado"]["estado"], "ENVIADA")
        if clave == "sale":
            self.assertEqual(self.db.get(Venta, 1).estado, "PENDIENTE")
            r = self.ok("cloud", {"idPosTxs": tx})["resultado"]
            self.assertEqual(r["estado"], "RECUPERADA_POS")

    return test


for args in CASOS:
    if args[1]:
        setattr(Integracion, "test_aviso_" + args[0], caso_webhook(*args))


class Opcionales(unittest.TestCase):
    def test_venta_beneficio(self):
        for tipo in range(7):
            v = parametros(
                "sale",
                dict(
                    intento=1,
                    amount=5000,
                    employeeId=9999,
                    saleType=tipo,
                    authBio=True,
                    authType=0,
                    rutToValidate="12345678-9",
                    amountWithValidation=4900,
                    paymentCategory="FOOD_BENEFIT",
                ),
            )
            self.assertEqual(v["saleType"], tipo)
            self.assertNotIn("paymentMethod", v)

    def test_datos_no_confirmatorios(self):
        for codigo in (2001, 2002, 96):
            r = interpretar(
                "sale",
                dict(
                    code=1,
                    status="OK",
                    data=dict(
                        idPosTxs=1,
                        response={"FunctionCode": 100, "ResponseCode": codigo},
                    ),
                ),
                {},
            )
            self.assertEqual(r["estado"], "INCIERTO")
        r = interpretar(
            "close",
            dict(
                code=1,
                status="OK",
                data={"functionCode": 103, "responseCode": 0, "Success": False},
            ),
            {},
        )
        self.assertEqual(r["estado"], "INCONSISTENTE")
        r = interpretar(
            "bioauth",
            dict(
                code=1,
                status="OK",
                data={
                    "functionCode": 121,
                    "responseCode": 0,
                    "rutMatch": True,
                    "rutCheckResult": 1,
                },
            ),
            {"authType": 1},
        )
        self.assertEqual(r["estado"], "SIN_VALIDAR")

    def test_codigo_1007_anidado(self):
        r = interpretar(
            "get_transaction",
            dict(
                code=1,
                status="OK",
                data=dict(idPosTxs=6, response=dict(functionCode=100, responseCode=1007)),
            ),
            {"idPosTxs": 5},
        )
        self.assertEqual(r["estado"], "NO_ENCONTRADA")

    def test_modo_contradictorio(self):
        r = interpretar(
            "c2cmode",
            dict(
                code=1,
                status="OK",
                data=dict(response=dict(FunctionCode=129, ResponseCode=0, Active=False)),
            ),
            {"c2cMode": True},
        )
        self.assertEqual(r["estado"], "INCONSISTENTE")
