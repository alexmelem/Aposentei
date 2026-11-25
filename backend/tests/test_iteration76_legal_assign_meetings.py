# Iter 76: reunião jurídica parcelada (1x/2x/3x, juros do cliente via Asaas), designação manual de advogado (alerta equipe + aviso ao cliente), nome/OAB no chat
import os, re, time, uuid
from datetime import datetime, timezone
import pytest, requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
BASE = (os.environ.get('EXPO_PUBLIC_BACKEND_URL') or [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0]).rstrip('/')
B = BASE + "/api"
CREATED = {"users": [], "emails": []}
LW = "lw_carlos_mendes"


def login(email, pw):
    r = requests.post(f"{B}/auth/login", json={"email": email, "password": pw})
    if r.status_code != 200:
        pytest.skip(f"login falhou {email}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def signup(tag):
    t = uuid.uuid4().hex[:6]
    email = f"test_it76_{tag}_{t}@example.com"
    r = requests.post(f"{B}/auth/signup", json={"email": email, "password": "TEST_pass123", "name": f"TEST_IT76 {tag}", "phone": "11987654321"})
    assert r.status_code == 200, r.text
    p = r.json()
    CREATED["users"].append(p["user"]["user_id"]); CREATED["emails"].append(email)
    return p["user"]["user_id"], {"Authorization": f"Bearer {p['session_token']}"}, email


def make_legal(uid):
    db.users.update_one({"user_id": uid}, {"$set": {"cpf": "11144477735"}})
    db.adhesions.insert_one({"adhesion_id": f"adh_test76{uuid.uuid4().hex[:6]}", "user_id": uid, "with_lawyer": True, "rescinded_at": None, "accepted_at": datetime.now(timezone.utc)})


@pytest.fixture(scope="module")
def ctx():
    uid, h, email = signup("jur")
    make_legal(uid)
    admins = [a["user_id"] for a in db.users.find({"role": "admin"}, {"user_id": 1})]
    yield {"uid": uid, "h": h, "email": email, "admins": admins, "admin": login("equipe@inssfacil.com", "EquipeINSS2026"),
           "law": login("advogado@aposentei.com", "Advogado2026")}
    for u in CREATED["users"]:
        for c in ("adhesions", "legal_messages", "legal_meetings", "notifications", "user_sessions"):
            db[c].delete_many({"user_id": u})
        db.users.delete_one({"user_id": u})
    for e in CREATED["emails"]:
        db.notifications.delete_many({"user_id": {"$in": admins}, "title": "Designar advogado", "body": {"$regex": re.escape(e)}})


# Opções de pagamento da reunião
def test_meeting_options(ctx):
    r = requests.get(f"{B}/legal-meetings/options", headers=ctx["h"])
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["value"] == 150
    o = {x["n"]: x for x in d["options"]}
    assert set(o) == {1, 2, 3}
    assert o[1]["total"] == 150 and o[1]["interest"] == 0
    assert o[2]["total"] > 150 and o[3]["total"] > o[2]["total"]
    rate = 0.0299
    for n in (2, 3):
        pmt = round(150 * rate / (1 - (1 + rate) ** -n), 2)
        assert o[n]["installment"] == pmt, (n, o[n], pmt)
        assert abs(o[n]["interest"] - (o[n]["total"] - 150)) < 0.01


# Sem advogado designado: aguardando, bloqueado, sem auto-designação e equipe alertada uma vez
def test_no_lawyer_awaiting(ctx):
    g = requests.get(f"{B}/legal-chat/me", headers=ctx["h"])
    assert g.status_code == 200, g.text
    d = g.json()
    assert d["awaiting_lawyer"] is True and d["can_send"] is False
    assert not d["lawyer"].get("name") and not d["lawyer"].get("oab")
    requests.post(f"{B}/legal-chat/me/consent", headers=ctx["h"])
    m = requests.post(f"{B}/legal-chat/me/messages", json={"text": "TEST_ oi"}, headers=ctx["h"])
    assert m.status_code == 409 and m.json()["detail"] == "sem_advogado", m.text
    mt = requests.post(f"{B}/legal-meetings", json={"method": "pix_cartao"}, headers=ctx["h"])
    assert mt.status_code == 409 and mt.json()["detail"] == "sem_advogado", mt.text
    u = db.users.find_one({"user_id": ctx["uid"]})
    assert not u.get("responsible_lawyer_id"), "auto-designou advogado"


def test_team_alerted_once(ctx):
    time.sleep(1)
    u = db.users.find_one({"user_id": ctx["uid"]})
    first = u.get("legal_assign_alerted_at")
    assert first is not None
    requests.get(f"{B}/legal-chat/me", headers=ctx["h"])
    requests.get(f"{B}/legal-chat/me", headers=ctx["h"])
    assert db.users.find_one({"user_id": ctx["uid"]})["legal_assign_alerted_at"] == first
    for a in ctx["admins"]:
        n = db.notifications.count_documents({"user_id": a, "title": "Designar advogado", "body": {"$regex": re.escape(ctx["email"])}})
        assert n == 1, (a, n)


def test_alert_on_adhesion_accept_path(ctx):
    """_legal_need_lawyer também é disparado no aceite; aqui só checamos via GET de outro usuário novo."""
    uid, h, email = signup("jur2")
    make_legal(uid)
    assert requests.get(f"{B}/legal-chat/me", headers=h).json()["awaiting_lawyer"] is True
    time.sleep(1)
    assert db.users.find_one({"user_id": uid}).get("legal_assign_alerted_at")


# Designação pelo admin
def test_assign_requires_admin(ctx):
    r = requests.post(f"{B}/admin/clients/{ctx['uid']}/legal-lawyer", json={"lawyer_id": LW}, headers=ctx["h"])
    assert r.status_code == 403
    r = requests.post(f"{B}/admin/clients/{ctx['uid']}/legal-lawyer", json={"lawyer_id": LW}, headers=ctx["law"])
    assert r.status_code == 403


def test_assign_404(ctx):
    r = requests.post(f"{B}/admin/clients/{ctx['uid']}/legal-lawyer", json={"lawyer_id": "lw_nao_existe"}, headers=ctx["admin"])
    assert r.status_code == 404 and r.json()["detail"] == "lawyer_not_found"
    r = requests.post(f"{B}/admin/clients/user_nao_existe/legal-lawyer", json={"lawyer_id": LW}, headers=ctx["admin"])
    assert r.status_code == 404


def test_assign_ok_and_client_notified(ctx):
    r = requests.post(f"{B}/admin/clients/{ctx['uid']}/legal-lawyer", json={"lawyer_id": LW}, headers=ctx["admin"])
    assert r.status_code == 200 and r.json() == {"ok": True}, r.text
    u = db.users.find_one({"user_id": ctx["uid"]})
    assert u["responsible_lawyer_id"] == LW and u["responsible_lawyer_name"] == "Dr. Carlos Mendes"
    sm = db.legal_messages.find_one({"user_id": ctx["uid"], "sender": "sistema"})
    assert sm and "Advogado responsável designado: Dr. Carlos Mendes (OAB/RJ 234.567)" in sm["text"]
    n = db.notifications.find_one({"user_id": ctx["uid"], "title": "Chat com o advogado ativo"})
    assert n and "Dr. Carlos Mendes" in n["body"]
    r2 = requests.post(f"{B}/admin/clients/{ctx['uid']}/legal-lawyer", json={"lawyer_id": LW}, headers=ctx["admin"])
    assert r2.status_code == 200 and r2.json().get("unchanged") is True
    assert db.legal_messages.count_documents({"user_id": ctx["uid"], "sender": "sistema"}) == 1


def test_chat_shows_lawyer_after_assign(ctx):
    d = requests.get(f"{B}/legal-chat/me", headers=ctx["h"]).json()
    assert d["awaiting_lawyer"] is False and d["can_send"] is True
    assert d["lawyer"]["name"] == "Dr. Carlos Mendes" and d["lawyer"]["oab"] == "OAB/RJ 234.567"
    assert any(m["sender"] == "sistema" for m in d["messages"])
    m = requests.post(f"{B}/legal-chat/me/messages", json={"text": "TEST_ agora sim"}, headers=ctx["h"])
    assert m.status_code == 200
    lst = requests.get(f"{B}/lawyer/clients", headers=ctx["law"]).json()
    assert any(x["user_id"] == ctx["uid"] for x in lst)


# Compra da reunião
def _buy(ctx, body):
    db.legal_meetings.delete_many({"user_id": ctx["uid"]})
    return requests.post(f"{B}/legal-meetings", json=body, headers=ctx["h"], timeout=60)


def test_buy_invalid_installments(ctx):
    r = _buy(ctx, {"method": "cartao", "installments": 4})
    assert r.status_code == 400 and r.json()["detail"] == "parcelas_invalidas", r.text
    r = _buy(ctx, {"method": "cartao", "installments": 0})
    assert r.status_code == 400


def test_buy_pix_cartao(ctx):
    r = _buy(ctx, {"method": "pix_cartao", "installments": 3})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["installments"] == 1 and d["total_charged"] == 150 and d["asaas_payment_id"] and d["invoice_url"]
    rec = db.legal_meetings.find_one({"meeting_id": d["meeting_id"]})
    assert rec["installments"] == 1 and rec["total_charged"] == 150 and rec["lawyer_id"] == LW


@pytest.mark.parametrize("n", [2, 3])
def test_buy_card_installments(ctx, n):
    opts = {o["n"]: o for o in requests.get(f"{B}/legal-meetings/options", headers=ctx["h"]).json()["options"]}
    r = _buy(ctx, {"method": "cartao", "installments": n})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["installments"] == n and d["total_charged"] == opts[n]["total"] and d["asaas_installment_id"], d
    rec = db.legal_meetings.find_one({"meeting_id": d["meeting_id"]})
    assert rec["installments"] == n and rec["total_charged"] == opts[n]["total"]


def test_buy_conflict_open_meeting(ctx):
    r = requests.post(f"{B}/legal-meetings", json={"method": "pix_cartao"}, headers=ctx["h"])
    assert r.status_code == 409 and r.json()["detail"] == "reuniao_em_aberto"
