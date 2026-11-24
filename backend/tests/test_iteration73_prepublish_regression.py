# Iter 73: regressão pré-publicação (auth/telefone, páginas públicas, painel da equipe, médico) + troca de médico + analytics/event
# NUNCA envia laudo válido (Autentique) nem paga cobrança no Asaas.
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from pymongo import MongoClient

BASE_URL = ""
for line in open("/app/frontend/.env"):
    if line.startswith("EXPO_PUBLIC_BACKEND_URL="):
        BASE_URL = line.split("=", 1)[1].strip().strip('"').rstrip("/")
API = f"{BASE_URL}/api"


def _env(key):
    for line in open("/app/backend/.env"):
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')


def H(t):
    return {"Authorization": f"Bearer {t}"}


def _login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {email}: {r.status_code}")
    return r.json()["session_token"]


@pytest.fixture(scope="module")
def db():
    c = MongoClient(_env("MONGO_URL"))
    return c[_env("DB_NAME")]


@pytest.fixture(scope="module")
def admin():
    return _login("equipe@inssfacil.com", "EquipeINSS2026")


@pytest.fixture(scope="module")
def doctor():
    return _login("medico@aposentei.com", "Medico2026")


@pytest.fixture(scope="module")
def client_tok():
    return _login("teste@inssfacil.com", "teste123")


# ---------- Auth / cadastro com telefone
class TestAuth:
    def test_signup_requires_phone_and_flow(self, db):
        em = f"test_it73_{uuid.uuid4().hex[:6]}@example.com"
        r = requests.post(f"{API}/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "TEST_IT73 User"}, timeout=30)
        assert r.status_code == 422
        r = requests.post(f"{API}/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "TEST_IT73 User", "phone": "123"}, timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "telefone_invalido"
        r = requests.post(f"{API}/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "TEST_IT73 User", "phone": "(11) 98765-4321"}, timeout=30)
        assert r.status_code == 200, r.text
        uid, tok = r.json()["user"]["user_id"], r.json()["session_token"]
        try:
            assert r.json()["user"]["phone"]
            dup = requests.post(f"{API}/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "X", "phone": "11987654321"}, timeout=30)
            assert dup.status_code == 409
            lg = requests.post(f"{API}/auth/login", json={"email": em, "password": "TEST_pass123"}, timeout=30)
            assert lg.status_code == 200
            bad = requests.post(f"{API}/auth/login", json={"email": em, "password": "wrong"}, timeout=30)
            assert bad.status_code == 401
            me = requests.get(f"{API}/auth/me", headers=H(tok), timeout=30)
            assert me.status_code == 200 and me.json()["email"] == em
            # completar telefone/contato
            r2 = requests.put(f"{API}/auth/me/phone", json={"phone": "21912345678"}, headers=H(tok), timeout=30)
            assert r2.status_code == 200 and "21912345678" in r2.json()["phone"].replace(" ", "")
            r3 = requests.put(f"{API}/auth/me/contact", json={"name": "ab"}, headers=H(tok), timeout=30)
            assert r3.status_code == 400
            out = requests.post(f"{API}/auth/logout", headers=H(tok), timeout=30)
            assert out.status_code == 200
            me2 = requests.get(f"{API}/auth/me", headers=H(tok), timeout=30)
            assert me2.status_code == 401, f"token still valid after logout: {me2.status_code}"
        finally:
            db.users.delete_one({"user_id": uid})

    def test_signup_blank_name(self, db):
        em = f"test_it73b_{uuid.uuid4().hex[:6]}@example.com"
        r = requests.post(f"{API}/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "   ", "phone": "11987654321"}, timeout=30)
        if r.status_code == 200:
            db.users.delete_one({"user_id": r.json()["user"]["user_id"]})
        assert r.status_code in (400, 422), f"blank name accepted on signup ({r.status_code})"


# ---------- Páginas públicas
class TestPublic:
    @pytest.mark.parametrize("path,ctype", [("conheca", "text/html"), ("termos", "text/html"), ("privacidade", "text/html"), ("isencao", "text/html"),
                                            ("sitemap.xml", "xml"), ("robots.txt", "text/plain"), ("firebase.js", "javascript"), ("config", "json"), ("plan-options", "json")])
    def test_public_pages(self, path, ctype, client_tok):
        r = requests.get(f"{API}/{path}", headers=H(client_tok) if path == "plan-options" else {}, timeout=30)
        assert r.status_code == 200, f"{path} {r.status_code}"
        assert ctype in r.headers.get("content-type", ""), r.headers.get("content-type")

    def test_video_range(self):
        r = requests.get(f"{API}/media/aposentei_comercial_30s.mp4", headers={"Range": "bytes=0-1023"}, timeout=30)
        assert r.status_code == 206 and len(r.content) == 1024 and r.headers.get("content-range", "").startswith("bytes 0-1023/")


# ---------- Analytics
class TestAnalytics:
    def test_event_202(self):
        r = requests.post(f"{API}/analytics/event", json={"client_id": "TEST_cid_12345", "name": "screen_view", "params": {"screen": "home"}}, timeout=30)
        assert r.status_code == 202 and "ok" in r.json()

    def test_event_bad_name_and_validation(self):
        r = requests.post(f"{API}/analytics/event", json={"client_id": "TEST_cid_12345", "name": "Bad-Name!"}, timeout=30)
        assert r.status_code == 202 and r.json()["ok"] is False
        r = requests.post(f"{API}/analytics/event", json={"client_id": "short", "name": "x"}, timeout=30)
        assert r.status_code == 422


# ---------- Painel da equipe (abas principais)
class TestAdminTabs:
    @pytest.mark.parametrize("path", ["admin/clients", "admin/finance", "admin/promo-codes", "admin/doctors", "admin/integrations/health",
                                      "admin/laudo-orders", "admin/med-chats", "admin/tasks", "admin/config", "admin/requests", "admin/lawyers"])
    def test_admin_get(self, admin, path):
        r = requests.get(f"{API}/{path}", headers=H(admin), timeout=60)
        assert r.status_code == 200, f"{path}: {r.status_code} {r.text[:200]}"

    def test_admin_requires_admin(self, client_tok):
        assert requests.get(f"{API}/admin/laudo-orders", headers=H(client_tok), timeout=30).status_code == 403


# ---------- Médico
class TestDoctor:
    @pytest.mark.parametrize("path", ["doctor/orders", "doctor/finance", "doctor/availability", "doctor/terms"])
    def test_doctor_get(self, doctor, path):
        r = requests.get(f"{API}/{path}", headers=H(doctor), timeout=30)
        assert r.status_code == 200, f"{path}: {r.status_code} {r.text[:200]}"


# ---------- Troca de médico
@pytest.fixture(scope="module")
def rctx(db, admin):
    t = uuid.uuid4().hex[:6]
    now = datetime.now(timezone.utc)
    em = f"test_it73p_{t}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "TEST_IT73 Paciente", "phone": "11987654321"}, timeout=30)
    assert r.status_code == 200, r.text
    uid, ptok = r.json()["user"]["user_id"], r.json()["session_token"]
    db.users.update_one({"user_id": uid}, {"$set": {"private_app_ack_at": now, "terms_ack_at": now, "terms_ack_version": "2026-06"}})
    d1 = db.doctors.find_one({"email": "medico@aposentei.com"}, {"_id": 0}) or {}
    d1_id = d1.get("doctor_id") or db.users.find_one({"email": "medico@aposentei.com"})["doctor_id"]
    rd = requests.post(f"{API}/admin/doctors", headers=H(admin), json={"name": "TEST_IT73 Dra Segunda", "crm": "TEST-12345-SP", "email": f"test_it73d_{t}@example.com",
                                                                     "password": "TEST_pass123", "fee": 90}, timeout=30)
    assert rd.status_code == 200, rd.text
    d2 = rd.json()
    rd3 = requests.post(f"{API}/admin/doctors", headers=H(admin), json={"name": "TEST_IT73 Dr Inativo", "crm": "TEST-99999-SP", "email": f"test_it73i_{t}@example.com",
                                                                      "password": "TEST_pass123", "active": False}, timeout=30)
    assert rd3.status_code == 200, rd3.text
    d3 = rd3.json()
    ids = {k: f"ld_test73{t}{k}" for k in ("pago", "agendado", "assinando", "vencido")}
    base = {"user_id": uid, "client_name": "TEST_IT73 Paciente", "doctor_id": d1_id, "doctor_name": d1.get("name", "Dr. Teste"), "price": 150, "created_at": now}
    db.laudo_orders.insert_many([
        {**base, "order_id": ids["pago"], "status": "pago", "paid_at": now - timedelta(minutes=5), "chat_opened_at": now - timedelta(minutes=5)},
        {**base, "order_id": ids["agendado"], "user_id": "TEST_it73_other", "status": "agendado", "paid_at": now - timedelta(days=1), "scheduled_at": now + timedelta(days=1)},
        {**base, "order_id": ids["assinando"], "user_id": "TEST_it73_other2", "status": "laudo_assinando", "paid_at": now - timedelta(days=1)},
        {**base, "order_id": ids["vencido"], "user_id": "TEST_it73_other3", "status": "pago", "paid_at": now - timedelta(days=10), "deadline_at": now - timedelta(days=2)},
    ])
    yield {"uid": uid, "ptok": ptok, "d1": d1_id, "d2": d2, "d3": d3, "ids": ids}
    oids = list(ids.values())
    db.med_messages.delete_many({"order_id": {"$in": oids}})
    db.laudo_orders.delete_many({"order_id": {"$in": oids}})
    db.audit_log.delete_many({"order_id": {"$in": oids}})
    db.notifications.delete_many({"user_id": {"$in": [uid, d2["user_id"]]}})
    for d in (d2, d3):
        db.doctors.delete_one({"doctor_id": d["doctor_id"]})
        db.users.delete_one({"user_id": d["user_id"]})
    db.users.delete_one({"user_id": uid})


class TestReassign:
    def test_list_has_deadline_and_overdue(self, admin, rctx):
        rows = {o["order_id"]: o for o in requests.get(f"{API}/admin/laudo-orders", headers=H(admin), timeout=30).json()}
        ids = rctx["ids"]
        assert rows[ids["pago"]]["deadline_at"] and rows[ids["pago"]]["overdue"] is False
        assert rows[ids["vencido"]]["overdue"] is True
        assert rows[ids["assinando"]]["deadline_at"] is None

    def test_rules(self, admin, rctx):
        ids = rctx["ids"]
        u = f"{API}/admin/laudo-orders/%s/reassign"
        assert requests.post(u % "ld_nope_x", headers=H(admin), json={"doctor_id": rctx["d2"]["doctor_id"]}, timeout=30).status_code == 404
        assert requests.post(u % ids["pago"], headers=H(admin), json={"doctor_id": rctx["d1"]}, timeout=30).status_code == 400
        assert requests.post(u % ids["pago"], headers=H(admin), json={"doctor_id": "dr_nope"}, timeout=30).status_code == 404
        assert requests.post(u % ids["pago"], headers=H(admin), json={"doctor_id": rctx["d3"]["doctor_id"]}, timeout=30).status_code == 404
        assert requests.post(u % ids["assinando"], headers=H(admin), json={"doctor_id": rctx["d2"]["doctor_id"]}, timeout=30).status_code in (400, 409)
        assert requests.post(u % ids["pago"], headers=H(rctx["ptok"]), json={"doctor_id": rctx["d2"]["doctor_id"]}, timeout=30).status_code == 403

    def test_reassign_success(self, admin, rctx, db):
        ids, d2 = rctx["ids"], rctx["d2"]
        r = requests.post(f"{API}/admin/laudo-orders/{ids['pago']}/reassign", headers=H(admin), json={"doctor_id": d2["doctor_id"]}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["doctor_name"] == d2["name"]
        o = db.laudo_orders.find_one({"order_id": ids["pago"]})
        assert o["doctor_id"] == d2["doctor_id"] and o["status"] == "pago" and o["doctor_fee"] == 90
        dl = o["deadline_at"].replace(tzinfo=timezone.utc)
        assert dl > datetime.now(timezone.utc) + timedelta(hours=24)
        msgs = list(db.med_messages.find({"order_id": ids["pago"]}, {"_id": 0}))
        assert any("transferido" in (m.get("text") or "").lower() for m in msgs), msgs
        assert db.notifications.find_one({"user_id": rctx["uid"], "title": "Novo médico no seu atendimento"})
        # paciente ainda vê o chat
        assert requests.get(f"{API}/med-chat/{ids['pago']}", headers=H(rctx["ptok"]), timeout=30).status_code == 200
        # novo médico vê o pedido; antigo não
        d2tok = _login(d2["email"], "TEST_pass123")
        ords = requests.get(f"{API}/doctor/orders", headers=H(d2tok), timeout=30).json()
        flat = ords if isinstance(ords, list) else sum([v for v in ords.values() if isinstance(v, list)], [])
        assert any(x.get("order_id") == ids["pago"] for x in flat)
        assert requests.get(f"{API}/med-chat/{ids['pago']}", headers=H(d2tok), timeout=30).status_code == 200

    def test_reassign_agendado_clears_schedule(self, admin, rctx, db):
        ids = rctx["ids"]
        r = requests.post(f"{API}/admin/laudo-orders/{ids['agendado']}/reassign", headers=H(admin), json={"doctor_id": rctx["d2"]["doctor_id"]}, timeout=30)
        assert r.status_code == 200, r.text
        o = db.laudo_orders.find_one({"order_id": ids["agendado"]})
        assert o["status"] == "pago" and "scheduled_at" not in o

    def test_reassign_overdue_clears_overdue(self, admin, rctx):
        ids = rctx["ids"]
        r = requests.post(f"{API}/admin/laudo-orders/{ids['vencido']}/reassign", headers=H(admin), json={"doctor_id": rctx["d2"]["doctor_id"]}, timeout=30)
        assert r.status_code == 200
        rows = {o["order_id"]: o for o in requests.get(f"{API}/admin/laudo-orders", headers=H(admin), timeout=30).json()}
        assert rows[ids["vencido"]]["overdue"] is False


# ---------- Cliente: telas principais (somente leitura no usuário de teste)
class TestClientReads:
    @pytest.mark.parametrize("path", ["documents", "benefit-docs", "pending", "checklist", "billing", "case", "notifications", "triage/latest",
                                      "laudo/offer", "adhesion", "my-promo", "referral", "personal-docs/status", "contato/whatsapp", "bpc-family", "doc-requirements"])
    def test_client_get(self, client_tok, path):
        r = requests.get(f"{API}/{path}", headers=H(client_tok), timeout=60)
        assert r.status_code in (200, 404), f"{path}: {r.status_code} {r.text[:200]}"
        assert r.status_code == 200 or path in ("adhesion", "triage/latest"), f"{path}: {r.status_code}"

    def test_whatsapp_locked_for_new_user(self, db):
        em = f"test_it73w_{uuid.uuid4().hex[:6]}@example.com"
        r = requests.post(f"{API}/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "TEST_IT73 Wpp", "phone": "11987654321"}, timeout=30)
        uid, tok = r.json()["user"]["user_id"], r.json()["session_token"]
        try:
            w = requests.get(f"{API}/contato/whatsapp", headers=H(tok), timeout=30)
            print("WPP new user:", w.status_code, w.text[:200])
            assert w.status_code in (403, 200)
            if w.status_code == 200:
                assert not w.json().get("url") and not w.json().get("link"), w.text
            q = requests.post(f"{API}/ai/quiz/start", headers=H(tok), json={}, timeout=90)
            print("QUIZ start:", q.status_code, q.text[:300])
            assert q.status_code == 200
        finally:
            db.users.delete_one({"user_id": uid})
            db.quizzes.delete_many({"user_id": uid})

    def test_invalid_promo(self, client_tok):
        r = requests.get(f"{API}/promo-codes/TEST_NAOEXISTE", headers=H(client_tok), timeout=30)
        assert r.status_code in (200, 404)
        if r.status_code == 200:
            assert not r.json().get("valid", False)


# ---------- Adesão com e sem código de desconto (sem cobrança Asaas: o plano só cobra após a concessão)
class TestAdhesionPromo:
    def test_adhesion_with_and_without_promo(self, db, admin):
        code = f"TEST73{uuid.uuid4().hex[:4].upper()}"
        rp = requests.post(f"{API}/admin/promo-codes", headers=H(admin), json={"code": code, "pct": 20}, timeout=30)
        assert rp.status_code == 200, rp.text
        users = []
        try:
            for promo in (None, code, "TEST_INVALIDO"):
                em = f"test_it73a_{uuid.uuid4().hex[:6]}@example.com"
                s = requests.post(f"{API}/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "TEST_IT73 Adesao", "phone": "11987654321"}, timeout=30).json()
                users.append(s["user"]["user_id"]); tok = s["session_token"]
                bad = requests.post(f"{API}/adhesion", headers=H(tok), json={"with_lawyer": False, "accepted": False, "authorize_discount": True}, timeout=30)
                assert bad.status_code == 400
                body = {"with_lawyer": False, "accepted": True, "authorize_discount": True}
                if promo:
                    body["promo_code"] = promo
                r = requests.post(f"{API}/adhesion", headers=H(tok), json=body, timeout=60)
                print("ADH", promo, r.status_code, r.text[:250])
                assert r.status_code in (200, 400), r.text
                if promo == code:
                    a = db.adhesions.find_one({"user_id": users[-1]}, {"_id": 0})
                    assert a and a.get("promo_pct") == 20 and a["price"] < a["price_before_promo"]
                elif promo is None:
                    a = db.adhesions.find_one({"user_id": users[-1]}, {"_id": 0})
                    assert a and not a.get("promo_pct")
        finally:
            db.promo_codes.delete_one({"code": code})
            for u in users:
                db.adhesions.delete_many({"user_id": u}); db.users.delete_one({"user_id": u}); db.notifications.delete_many({"user_id": u})
                db.tasks.delete_many({"user_id": u}); db.cases.delete_many({"user_id": u})


# ---------- Usuário sem telefone: completar pelo PUT /auth/me/contact (contact_complete = endereço, não telefone)
class TestContactGate:
    def test_contact_incomplete_flag(self, db):
        em = f"test_it73c_{uuid.uuid4().hex[:6]}@example.com"
        s = requests.post(f"{API}/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "TEST_IT73 Contato", "phone": "11987654321"}, timeout=30).json()
        uid, tok = s["user"]["user_id"], s["session_token"]
        try:
            db.users.update_one({"user_id": uid}, {"$unset": {"phone": ""}})
            me = requests.get(f"{API}/auth/me", headers=H(tok), timeout=30).json()
            assert not me.get("phone"), me  # front-end (profileOk) manda para /complete-phone
            r = requests.put(f"{API}/auth/me/contact", headers=H(tok), json={"phone": "11987654321"}, timeout=30)
            assert r.status_code == 200 and requests.get(f"{API}/auth/me", headers=H(tok), timeout=30).json().get("phone")
        finally:
            db.users.delete_one({"user_id": uid})
