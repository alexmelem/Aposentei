# Iteration 50: repasses aos advogados — valor por reunião, % sobre boletos pagos, advogado responsável, PIX Asaas (mock in-process)
import sys
import uuid
import asyncio
from datetime import datetime, timedelta, timezone

import httpx
import pytest
import requests
from fastapi import HTTPException

from test_iteration48_laudo_cancel_refund_fee_reminder import BASE, DB, ADMIN, _env, _h, _login, _fresh_db

sys.path.insert(0, "/app/backend")
TOKEN = _env("ASAAS_WEBHOOK_TOKEN")
LAWYERS, USERS, APPTS, BILLS, EVENTS = [], [], [], [], []


def _signup(name="TEST_Payout Cliente"):
    em = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": em, "password": "TEST_pass123", "name": name}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    USERS.append(j["user"]["user_id"])
    return j["session_token"], j["user"]


def _appt(uid, source=None):
    aid = f"apt_TEST_{uuid.uuid4().hex[:8]}"
    DB.appointments.insert_one({"appointment_id": aid, "user_id": uid, "lawyer_id": None, "lawyer_name": None, "status": "aguardando_advogado",
                                "scheduled_at": datetime.now(timezone.utc) + timedelta(days=5), "created_at": datetime.now(timezone.utc), "source": source, "topic": "TEST_"})
    APPTS.append(aid)
    return aid


def _bill(uid, value=500.0, n=1):
    pid = f"demo_TEST_{uuid.uuid4().hex[:10]}"
    DB.billings.update_one({"user_id": uid}, {"$setOnInsert": {"TEST": True}, "$push": {"payments": {"asaas_payment_id": pid, "value": value, "status": "PENDING", "installment_number": n}}}, upsert=True)
    BILLS.append(uid)
    return pid


def _hook(event, pid, value=500.0):
    eid = f"evt_TEST_{uuid.uuid4().hex[:10]}"
    EVENTS.append(eid)
    st = "CONFIRMED" if event == "PAYMENT_CONFIRMED" else "RECEIVED"
    return requests.post(f"{BASE}/api/webhooks/asaas", headers={"asaas-access-token": TOKEN},
                         json={"id": eid, "event": event, "payment": {"id": pid, "status": st, "value": value, "description": "TEST_"}}, timeout=30)


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for lid in LAWYERS:
        DB.lawyer_payouts.delete_many({"lawyer_id": lid})
        DB.lawyers.delete_one({"lawyer_id": lid})
    for a in APPTS:
        DB.appointments.delete_one({"appointment_id": a})
    for u in set(BILLS):
        DB.billings.delete_one({"user_id": u, "TEST": True})
    for e in EVENTS:
        DB.asaas_events.delete_one({"event_id": e})
    for u in USERS:
        DB.users.delete_one({"user_id": u})
        DB.user_sessions.delete_many({"user_id": u})
        DB.notifications.delete_many({"user_id": u})


@pytest.fixture(scope="module")
def adm():
    return _h(_login(ADMIN))


def _mk_lawyer(adm, **kw):
    body = {"name": f"TEST_Adv {uuid.uuid4().hex[:4]}", "email": f"test_{uuid.uuid4().hex[:6]}@example.com", "specialty": "Previdenciário", "oab": "SP 000"}
    body.update(kw)
    r = requests.post(f"{BASE}/api/admin/lawyers", json=body, headers=adm, timeout=30)
    assert r.status_code == 200, r.text
    lid = r.json()["lawyer_id"]
    LAWYERS.append(lid)
    return lid


def _get_lawyer(adm, lid):
    rows = requests.get(f"{BASE}/api/admin/lawyers", headers=adm, timeout=30).json()
    return next(x for x in rows if x["lawyer_id"] == lid)


# ---- Cadastro do advogado: valor da reunião, percentual, PIX
class TestLawyerFields:
    def test_create_and_get(self, adm):
        lid = _mk_lawyer(adm, meeting_fee=120.5, success_pct=30, pix_key="test@example.com", pix_key_type="email")
        l = _get_lawyer(adm, lid)
        assert l["meeting_fee"] == 120.5 and l["success_pct"] == 30 and l["pix_key"] == "test@example.com" and l["pix_key_type"] == "EMAIL"

    def test_update_and_get(self, adm):
        lid = _mk_lawyer(adm)
        assert _get_lawyer(adm, lid)["meeting_fee"] == 0
        r = requests.put(f"{BASE}/api/admin/lawyers/{lid}", json={"meeting_fee": 80, "success_pct": 12.5, "pix_key": "52998224725", "pix_key_type": "CPF"}, headers=adm, timeout=30)
        assert r.status_code == 200, r.text
        l = _get_lawyer(adm, lid)
        assert l["meeting_fee"] == 80 and l["success_pct"] == 12.5 and l["pix_key"] == "52998224725"

    def test_validation(self, adm):
        base = {"name": "TEST_Bad", "email": "test_bad@example.com", "specialty": "x", "oab": "x"}
        assert requests.post(f"{BASE}/api/admin/lawyers", json={**base, "success_pct": 101}, headers=adm, timeout=30).status_code == 422
        assert requests.post(f"{BASE}/api/admin/lawyers", json={**base, "meeting_fee": -1}, headers=adm, timeout=30).status_code == 422
        lid = LAWYERS[0]
        assert requests.put(f"{BASE}/api/admin/lawyers/{lid}", json={"success_pct": 150}, headers=adm, timeout=30).status_code == 422
        assert _get_lawyer(adm, lid)["success_pct"] == 30


# ---- Advogado responsável (primeira reunião), repasse por reunião, % por boleto pago
class TestResponsibleAndPayouts:
    def test_assign_sets_responsible_once(self, adm):
        a = _mk_lawyer(adm, meeting_fee=100, success_pct=20)
        b = _mk_lawyer(adm, meeting_fee=50, success_pct=10)
        _, u = _signup()
        ap1, ap2 = _appt(u["user_id"]), _appt(u["user_id"])
        assert requests.post(f"{BASE}/api/admin/appointments/{ap1}/assign", json={"lawyer_id": a}, headers=adm, timeout=30).status_code == 200
        assert DB.users.find_one({"user_id": u["user_id"]})["responsible_lawyer_id"] == a
        assert requests.post(f"{BASE}/api/admin/appointments/{ap2}/assign", json={"lawyer_id": b}, headers=adm, timeout=30).status_code == 200
        assert DB.users.find_one({"user_id": u["user_id"]})["responsible_lawyer_id"] == a
        TestResponsibleAndPayouts.ctx = {"a": a, "b": b, "u": u, "ap1": ap1, "ap2": ap2}

    def test_duvidas_does_not_set(self, adm):
        a = self.ctx["a"]
        _, u = _signup()
        ap = _appt(u["user_id"], source="duvidas")
        assert requests.post(f"{BASE}/api/admin/appointments/{ap}/assign", json={"lawyer_id": a}, headers=adm, timeout=30).status_code == 200
        assert not DB.users.find_one({"user_id": u["user_id"]}).get("responsible_lawyer_id")
        TestResponsibleAndPayouts.ctx["u_noresp"] = u

    def test_concluido_creates_one_reuniao(self, adm):
        c = self.ctx
        for _ in range(2):
            r = requests.post(f"{BASE}/api/admin/appointments/{c['ap1']}/status", json={"status": "concluido"}, headers=adm, timeout=30)
            assert r.status_code == 200
        rows = list(DB.lawyer_payouts.find({"kind": "reuniao", "ref": c["ap1"]}))
        assert len(rows) == 1 and rows[0]["value"] == 100 and rows[0]["lawyer_id"] == c["a"] and rows[0]["status"] == "a_pagar"
        assert rows[0]["client_name"] == "TEST_Payout Cliente"
        # ap2 com advogado B (fee 50) gera repasse para B, não para o responsável
        requests.post(f"{BASE}/api/admin/appointments/{c['ap2']}/status", json={"status": "concluido"}, headers=adm, timeout=30)
        r2 = DB.lawyer_payouts.find_one({"kind": "reuniao", "ref": c["ap2"]})
        assert r2 and r2["lawyer_id"] == c["b"] and r2["value"] == 50

    def test_concluido_zero_fee_no_payout(self, adm):
        z = _mk_lawyer(adm)
        _, u = _signup()
        ap = _appt(u["user_id"])
        requests.post(f"{BASE}/api/admin/appointments/{ap}/assign", json={"lawyer_id": z}, headers=adm, timeout=30)
        requests.post(f"{BASE}/api/admin/appointments/{ap}/status", json={"status": "concluido"}, headers=adm, timeout=30)
        assert DB.lawyer_payouts.count_documents({"ref": ap}) == 0

    def test_webhook_percentual_no_dup(self):
        c = self.ctx
        pid = _bill(c["u"]["user_id"], 500.0, 2)
        assert _hook("PAYMENT_CONFIRMED", pid).status_code == 200
        assert _hook("PAYMENT_RECEIVED", pid).status_code == 200
        rows = list(DB.lawyer_payouts.find({"kind": "percentual", "ref": pid}))
        assert len(rows) == 1, rows
        assert rows[0]["value"] == 100.0 and rows[0]["base_value"] == 500.0 and rows[0]["lawyer_id"] == c["a"]
        assert "Parcela 2" in rows[0]["label"] and "20%" in rows[0]["label"]

    def test_webhook_received_only(self):
        pid = _bill(self.ctx["u"]["user_id"], 333.33, None)
        assert _hook("PAYMENT_RECEIVED", pid, 333.33).status_code == 200
        row = DB.lawyer_payouts.find_one({"kind": "percentual", "ref": pid})
        assert row and row["value"] == round(333.33 * 0.2, 2)

    def test_webhook_no_responsible(self):
        pid = _bill(self.ctx["u_noresp"]["user_id"])
        assert _hook("PAYMENT_RECEIVED", pid).status_code == 200
        assert DB.lawyer_payouts.count_documents({"ref": pid}) == 0

    def test_webhook_bad_token(self):
        r = requests.post(f"{BASE}/api/webhooks/asaas", headers={"asaas-access-token": "wrong"}, json={"id": "evt_TEST_x"}, timeout=30)
        assert r.status_code == 401


    # ---- Lista e pagamento por PIX (mesma classe: xdist loadscope mantém a ordem/estado)
    def test_list_admin_and_403(self, adm):
        r = requests.get(f"{BASE}/api/admin/lawyer-payouts", headers=adm, timeout=30)
        assert r.status_code == 200 and isinstance(r.json(), list)
        assert all("_id" not in x for x in r.json())
        ids = {x["payout_id"] for x in r.json()}
        assert any(p["payout_id"] in ids for p in DB.lawyer_payouts.find({"lawyer_id": {"$in": LAWYERS}}))
        tok, _ = _signup()
        assert requests.get(f"{BASE}/api/admin/lawyer-payouts", headers=_h(tok), timeout=30).status_code == 403
        assert requests.post(f"{BASE}/api/admin/lawyer-payouts/lpo_x/pay", headers=_h(tok), timeout=30).status_code == 403

    def test_pay_without_pix(self, adm):
        c = TestResponsibleAndPayouts.ctx
        p = DB.lawyer_payouts.find_one({"kind": "reuniao", "ref": c["ap1"]})
        r = requests.post(f"{BASE}/api/admin/lawyer-payouts/{p['payout_id']}/pay", headers=adm, timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "advogado_sem_pix"
        assert DB.lawyer_payouts.find_one({"payout_id": p["payout_id"]})["status"] == "a_pagar"

    def test_pay_asaas_not_configured_http(self, adm):
        c = TestResponsibleAndPayouts.ctx
        DB.lawyers.update_one({"lawyer_id": c["a"]}, {"$set": {"pix_key": "52998224725", "pix_key_type": "CPF"}})
        p = DB.lawyer_payouts.find_one({"kind": "reuniao", "ref": c["ap1"]})
        r = requests.post(f"{BASE}/api/admin/lawyer-payouts/{p['payout_id']}/pay", headers=adm, timeout=30)
        assert r.status_code == 400 and "asaas_recusou" in r.json()["detail"], r.text
        assert DB.lawyer_payouts.find_one({"payout_id": p["payout_id"]})["status"] == "a_pagar"

    def test_pay_with_pix_mocked_then_409(self, adm, monkeypatch):
        import server as srv
        c = TestResponsibleAndPayouts.ctx
        p = DB.lawyer_payouts.find_one({"kind": "reuniao", "ref": c["ap1"]})
        calls = []

        async def fake_asaas(method, path, body=None, params=None):
            calls.append((method, path, body))
            return {"id": "tr_TEST", "status": "PENDING"}
        monkeypatch.setattr(srv, "_asaas", fake_asaas)

        async def run():
            _fresh_db(srv)
            return await srv.admin_pay_lawyer(p["payout_id"], admin={"user_id": "TEST_admin"})
        res = asyncio.run(run())
        assert res["ok"] and res["transfer_id"] == "tr_TEST"
        assert calls[0][1] == "/transfers" and calls[0][2]["value"] == 100.0 and calls[0][2]["pixAddressKey"] == "52998224725" and calls[0][2]["pixAddressKeyType"] == "CPF"
        d = DB.lawyer_payouts.find_one({"payout_id": p["payout_id"]})
        assert d["status"] == "pago" and d["transfer_id"] == "tr_TEST" and d.get("paid_at")
        DB.audit_log.delete_many({"payout_id": p["payout_id"]})
        r = requests.post(f"{BASE}/api/admin/lawyer-payouts/{p['payout_id']}/pay", headers=adm, timeout=30)
        assert r.status_code == 409

    def test_pay_network_error_not_stuck(self, monkeypatch):
        """Erro de rede (timeout) no Asaas: o repasse vai para 'verificar' (o PIX pode ter saído) e a equipe resolve depois de conferir no Asaas."""
        import server as srv
        c = TestResponsibleAndPayouts.ctx
        p = DB.lawyer_payouts.find_one({"kind": "percentual", "lawyer_id": c["a"], "status": "a_pagar"})

        async def boom(method, path, body=None, params=None):
            raise httpx.ConnectTimeout("TEST timeout")
        monkeypatch.setattr(srv, "_asaas", boom)

        async def run():
            _fresh_db(srv)
            try:
                await srv.admin_pay_lawyer(p["payout_id"], admin={"user_id": "TEST_admin"})
            except Exception:
                pass
        asyncio.run(run())
        st = DB.lawyer_payouts.find_one({"payout_id": p["payout_id"]})["status"]
        DB.lawyer_payouts.update_one({"payout_id": p["payout_id"]}, {"$set": {"status": "a_pagar"}})
        assert st == "verificar", f"payout in '{st}' after network error (expected verificar)"
