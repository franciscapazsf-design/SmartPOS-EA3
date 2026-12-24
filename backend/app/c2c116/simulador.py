"""Proveedor ficticio para ensayar el mismo contrato sin abrir conexiones de red."""

import json
from itertools import count
from threading import Lock

import httpx

from .manual import OPS

DEMO = {"idTerminal": "80000001", "idSucursal": 1, "serialNumber": "DEMO00000001"}
OTRO = {"idTerminal": "80000002", "idSucursal": 2, "serialNumber": "DEMO00000002"}


class Simulador:
    def __init__(self):
        self.lock = Lock()
        from secrets import randbelow

        self.ids = count(10000 + randbelow(1000000000))
        self.cloud = {
            1: dict(
                functionCode=100,
                responseCode=0,
                amount=1000,
                ticket="EJEMPLO",
                operationId=1,
                paymentMethod=8,
            )
        }
        self.lotes = {}
        self.avisos = {}

    def transporte(self, escenario):
        def responder(req):
            with self.lock:
                return httpx.Response(200, json=self.respuesta(req, escenario))

        return httpx.MockTransport(responder)

    def respuesta(self, req, escenario):
        path = req.url.path

        def ok(data):
            return {"code": 1, "status": "OK", "data": data}

        if path == "/api/version":
            return {"version": "0.0.0"}
        if path == "/api/postxs/auth":
            return ok({"token": "solo-simulacion", "expires_in": 86400})
        if path == "/api/posdata":
            suc = req.url.params.get("idsucursal")
            return ok([p for p in (DEMO, OTRO) if not suc or str(p["idSucursal"]) == suc])
        if req.method == "GET":
            tx = int(path.rsplit("/", 1)[1])
            return (
                ok(self.cloud[tx])
                if tx in self.cloud
                else {"code": 0, "status": "ERROR", "data": None}
            )
        b = json.loads(req.content)
        fn = b["command"]
        assert path == next(op.ruta for op in OPS.values() if op.numero == fn)
        tid = b["idTerminal"]

        def venta(numero, ticket, monto):
            return dict(
                functionCode=100,
                responseCode=0,
                ticket=ticket,
                amount=monto,
                operationId=numero,
                paymentMethod=8,
            )

        lote = self.lotes.setdefault(
            tid,
            {
                1: venta(1, "EJEMPLO", 1000),
                2: dict(functionCode=102, responseCode=0, success=True, operationId=11),
                3: dict(functionCode=108, responseCode=0, success=True, operationId=12),
            },
        )
        for i in (1, 2, 3):
            if i in lote:
                self.cloud.setdefault(i, lote[i])
        tx = next(self.ids)
        resp = dict(functionCode=fn, responseCode=0)
        if fn == 106:
            resp["connected"] = True
        elif fn == 100:
            resp = venta(tx, b["ticketNumber"], b["amount"])
        elif fn == 99:
            resp = lote.get(b["idPosTxs"], dict(functionCode=100, responseCode=1007))
            if "webhook" not in b:
                return ok(resp)
        elif fn in (105, 103):
            if not b["printOnPos"]:
                resp["saleDetails"] = [d for d in lote.values() if d["functionCode"] == 100]
            if fn == 103:
                resp["success"] = True
                lote.clear()
        elif fn in (102, 108):
            resp.update(success=True, operationId=b.get("operationId", tx))
        elif fn == 109:
            opciones = [
                d
                for d in lote.values()
                if d["functionCode"] == 100
                and (b["operationId"] == 0 or d["operationId"] == b["operationId"])
            ]
            if opciones:
                resp = {**opciones[-1], "functionCode": 109}
            else:
                resp["responseCode"] = 1007
        elif fn == 121:
            resp.update(rutMatch=True, rutCheckResult=2 if b["authType"] == 1 else 1)
        elif fn == 129:
            resp["active"] = b["c2cMode"]
        if fn == 100 and b.get("authBio"):
            resp.update(rutMatch=True, rutCheckResult=2 if b["authType"] == 1 else 1)
            resp["amount"] = b.get("amountWithValidation", b["amount"])
        if fn == 100 and escenario == "rechazo":
            resp["responseCode"] = 5
        if fn in (100, 102, 108):
            self.cloud[tx] = resp
            if not resp["responseCode"]:
                lote[tx] = resp
        datos = dict(idPosTxs=tx, customId=b["customId"])
        if "webhook" in b:
            self.avisos[tx] = ok({**datos, "response": resp})
            return ok(datos)
        if fn == 100 and escenario == "incierto":
            return ok(datos)
        return ok({**datos, "response": resp})


simulador = Simulador()
