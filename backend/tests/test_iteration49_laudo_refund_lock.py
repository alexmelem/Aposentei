# Iteration 49: estorno da consulta médica — trava 'reembolsando' antes do Asaas, volta o status se o Asaas falhar, chamadas simultâneas geram 1 estorno
import sys
import uuid
import asyncio
import threading
from datetime import datetime, timedelta, timezone

import pytest
import requests
from fastapi import HTTPException

from test_iteration48_laudo_cancel_refund_fee_reminder import (BASE, DB, DOCTOR_ID, DOCTOR_UID, AVAIL, _signup, _far_ok, _h, _fresh_db,
                                                                CREATED_ORDERS, CREATED_USERS)

sys.path.insert(0, "/app/backend")


def _order(uid, status="agendado", when=None, pay="demo"):
    oid = f"ld_TEST_49{uuid.uuid4().hex[:6]}"
    DB.laudo_orders.insert_one({"order_id": oid, "user_id": uid, "client_name": "TEST_Lock Cliente", "doctor_id": DOCTOR_ID, "doctor_name": "Dr. Teste Médico",
                                "price": 150.0, "doctor_fee": 100.0, "asaas_payment_id": f"{pay}_TEST_{oid}", "status": status, "scheduled_at": when,
                                "google_event_id": None, "created_at": datetime.now(timezone.utc)})
    CREATED_ORDERS.append(oid)
    return oid


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for o in CREATED_ORDERS:
        DB.laudo_orders.delete_one({"order_id": o})
    for u in CREATED_USERS:
        DB.users.delete_one({"user_id": u})
        DB.user_sessions.delete_many({"user_id": u})
        DB.notifications.delete_many({"user_id": u})
    DB.notifications.delete_many({"user_id": DOCTOR_UID, "body": {"$regex": "TEST_"}})
    DB.doctors.update_one({"doctor_id": DOCTOR_ID}, {"$set": {"availability": AVAIL}})


@pytest.fixture(scope="module")
def client():
    return _signup()


@pytest.fixture(scope="module")
def srv():
    import server
    return server


def _mute(srv, monkeypatch):
    async def fake_email(*, to, subject, html, force=False):
        return None
    async def no_g():
        return None
    monkeypatch.setattr(srv, "send_email", fake_email)
    monkeypatch.setattr(srv, "_google_settings", no_g)
    monkeypatch.setenv("ASAAS_API_KEY", "$aact_hmlg_TEST")


class TestRefundLock:
    # status já é 'reembolsando' no banco no momento em que o Asaas é chamado
    def test_lock_before_asaas(self, srv, monkeypatch, client):
        _, u = client
        oid = _order(u["user_id"], when=_far_ok(), pay="pay")
        seen = []
        _mute(srv, monkeypatch)

        async def fake_asaas(method, path, body=None, params=None):
            seen.append(DB.laudo_orders.find_one({"order_id": oid})["status"])
            return {"status": "REFUNDED"}
        monkeypatch.setattr(srv, "_asaas", fake_asaas)

        async def run():
            _fresh_db(srv)
            o = await srv.db.laudo_orders.find_one({"order_id": oid}, {"_id": 0})
            return await srv._laudo_cancel(o, "cliente", True)
        res = asyncio.run(run())
        assert seen == ["reembolsando"]
        assert res["status"] == "reembolsado"
        assert DB.laudo_orders.find_one({"order_id": oid})["status"] == "reembolsado"

    # Asaas falha: status volta ao anterior (agendado e pago)
    @pytest.mark.parametrize("prev", ["agendado", "pago"])
    def test_asaas_fail_reverts(self, srv, monkeypatch, client, prev):
        _, u = client
        oid = _order(u["user_id"], status=prev, when=_far_ok() if prev == "agendado" else None, pay="pay")
        _mute(srv, monkeypatch)

        async def boom(method, path, body=None, params=None):
            raise HTTPException(status_code=502, detail="asaas_error")
        monkeypatch.setattr(srv, "_asaas", boom)

        async def run():
            _fresh_db(srv)
            o = await srv.db.laudo_orders.find_one({"order_id": oid}, {"_id": 0})
            return await srv._laudo_cancel(o, "equipe", True)
        with pytest.raises(HTTPException):
            asyncio.run(run())
        d = DB.laudo_orders.find_one({"order_id": oid})
        assert d["status"] == prev
        assert d.get("refunded_at") is None and d.get("cancelled_by") is None

    # duas chamadas simultâneas in-process: 1 estorno no Asaas, a outra recebe 409
    def test_concurrent_inprocess_single_refund(self, srv, monkeypatch, client):
        _, u = client
        oid = _order(u["user_id"], when=_far_ok(), pay="pay")
        calls = []
        _mute(srv, monkeypatch)

        async def slow(method, path, body=None, params=None):
            calls.append(path)
            await asyncio.sleep(0.5)
            return {"status": "REFUNDED"}
        monkeypatch.setattr(srv, "_asaas", slow)

        async def run():
            _fresh_db(srv)
            o = await srv.db.laudo_orders.find_one({"order_id": oid}, {"_id": 0})
            return await asyncio.gather(srv._laudo_cancel(dict(o), "cliente", True), srv._laudo_cancel(dict(o), "equipe", True), return_exceptions=True)
        res = asyncio.run(run())
        errs = [r for r in res if isinstance(r, HTTPException)]
        oks = [r for r in res if isinstance(r, dict)]
        assert len(calls) == 1
        assert len(oks) == 1 and oks[0]["status"] == "reembolsado"
        assert len(errs) == 1 and errs[0].status_code == 409 and errs[0].detail == "pedido_alterado"

    # duas chamadas HTTP simultâneas (cliente) no pedido 'pago': exatamente uma 200, o resto 409
    def test_concurrent_http(self, client):
        tok, u = client
        oid = _order(u["user_id"], status="pago")
        out = []
        n0 = DB.notifications.count_documents({"user_id": u["user_id"], "title": "Consulta médica cancelada"})

        def hit():
            r = requests.post(f"{BASE}/api/laudo/orders/{oid}/cancel", json={"refund": True}, headers=_h(tok), timeout=30)
            out.append(r.status_code)
        ts = [threading.Thread(target=hit) for _ in range(4)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        assert out.count(200) == 1, out
        assert all(c == 409 for c in out if c != 200), out
        assert DB.laudo_orders.find_one({"order_id": oid})["status"] == "reembolsado"
        n = DB.notifications.count_documents({"user_id": u["user_id"], "title": "Consulta médica cancelada"})
        assert n - n0 == 1, (n0, n)

    # pedido travado em 'reembolsando' não aceita novo cancelamento
    def test_reembolsando_blocks(self, client):
        tok, u = client
        oid = _order(u["user_id"], status="reembolsando", when=_far_ok())
        r = requests.post(f"{BASE}/api/laudo/orders/{oid}/cancel", json={"refund": True}, headers=_h(tok), timeout=30)
        assert r.status_code == 409
