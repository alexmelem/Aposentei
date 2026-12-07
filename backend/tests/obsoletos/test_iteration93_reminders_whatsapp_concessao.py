# Iteration 93: lembretes 3d/24h/1h (sem disparar os 3 juntos), phone_outbox (WhatsApp em fila sem Z-API),
# webhook de sessão paga -> WhatsApp, QR/instância Z-API, concessão gera boletos do pedido automatizado (pós),
# procuração pelo Autentique e textos legais sem termos proibidos.
import os
import subprocess
import sys
import uuid
import datetime as dt

import pytest
import requests
from pymongo import MongoClient


def _env(path, key):
    for line in open(path):
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')


BASE_URL = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or _env("/app/frontend/.env", "EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
API = f"{BASE_URL}/api"
HOST = BASE_URL.split("://", 1)[1]
MDB = MongoClient(_env("/app/backend/.env", "MONGO_URL"))[_env("/app/backend/.env", "DB_NAME")]
WEBHOOK_TOKEN = _env("/app/backend/.env", "ASAAS_WEBHOOK_TOKEN")
ADMIN = ("equipe@inssfacil.com", "EquipeINSS2026")
LAWYER = ("advogado@aposentei.com", "Advogado2026")
CLIENT = ("teste@inssfacil.com", "teste123")
C = {"users": [], "sessions": [], "events": [], "procs": [], "prot": []}


def login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {email}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def admin_h():
    return login(*ADMIN)


@pytest.fixture(scope="module")
def lawyer_h():
    return login(*LAWYER)


def new_client(name="TEST93 Cliente Silva", lawyer=False):
    email = f"test_iter93_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "TestSenha123", "name": name, "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    uid = r.json()["user"]["user_id"]
    C["users"].append(uid)
    if lawyer:
        MDB.users.update_one({"user_id": uid}, {"$set": {"cpf": "52998224725", "responsible_lawyer_id": "lw_carlos_mendes", "responsible_lawyer_name": "Carlos Mendes", "lawyer_source": "mural"}})
        MDB.consents.insert_one({"user_id": uid, "kind": "usuario_profissional", "version": "2026-11-v7", "at": dt.datetime.now(dt.timezone.utc)})
    return {"uid": uid, "email": email, "h": {"Authorization": f"Bearer {r.json()['session_token']}"}, "tok": r.json()["session_token"]}


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    snap = MDB.lawyers.find_one({"lawyer_id": "lw_carlos_mendes"}, {"_id": 0, "zapi_instance_id": 1, "zapi_instance_token": 1}) or {}
    yield
    if snap:
        MDB.lawyers.update_one({"lawyer_id": "lw_carlos_mendes"}, {"$set": snap})
    else:
        MDB.lawyers.update_one({"lawyer_id": "lw_carlos_mendes"}, {"$unset": {"zapi_instance_id": "", "zapi_instance_token": ""}})
    for sid in C["sessions"]:
        MDB.pro_sessions.delete_one({"session_id": sid})
        MDB.ledger_uc.delete_many({"sessao_id": sid})
        MDB.pro_payouts.delete_many({"session_id": sid})
        MDB.phone_outbox.delete_many({"ref": {"$regex": f"^pss:{sid}:"}})
    for e in C["events"]:
        MDB.asaas_events.delete_one({"event_id": e})
    for p in C["procs"]:
        MDB.procuracoes.delete_one({"proc_id": p})
    for uid in C["users"]:
        for col in ("users", "user_sessions", "consents", "notifications", "procuracoes", "protocolo_service", "cases", "support_messages"):
            MDB[col].delete_many({"user_id": uid})


# --- Lembretes: cada um só na sua janela
def _ins_session(delta):
    sid = f"pss_TEST93_{uuid.uuid4().hex[:8]}"
    C["sessions"].append(sid)
    now = dt.datetime.now(dt.timezone.utc)
    MDB.pro_sessions.insert_one({"session_id": sid, "token": uuid.uuid4().hex, "status": "pago", "pro_kind": "lawyer", "pro_id": "lw_carlos_mendes",
                                 "pro_name": "Carlos Mendes", "client_name": "TEST93 Externo", "client_email": "test_iter93_rem@example.com",
                                 "client_phone": "11987654321", "slot_start": now + delta, "value": 200, "created_at": now})
    return sid


def test_session_reminders_windows():
    s1 = _ins_session(dt.timedelta(minutes=50))
    s2 = _ins_session(dt.timedelta(days=2))
    s3 = _ins_session(dt.timedelta(hours=20))
    r = subprocess.run([sys.executable, "/app/backend/tests/run_session_reminders.py"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    out = {}
    for sid in (s1, s2, s3):
        d = MDB.pro_sessions.find_one({"session_id": sid})
        sent = [k for k in ("3d", "24h", "1h") if d.get(f"reminder_{k}_at")]
        ob = list(MDB.phone_outbox.find({"ref": {"$regex": f"^pss:{sid}:"}}, {"_id": 0}))
        out[sid] = (sent, ob)
    print(out)
    sent1, ob1 = out[s1]
    assert sent1 == ["1h"], sent1
    assert len(ob1) == 1 and ob1[0]["ref"].endswith(":1h") and ob1[0]["status"] == "aguardando_whatsapp" and "/api/sessao/" in ob1[0]["text"]
    sent3, ob3 = out[s3]
    assert sent3 == ["24h"] and len(ob3) == 1 and "/api/sessao/" not in ob3[0]["text"]
    sent2, ob2 = out[s2]
    assert len(sent2) == 1, sent2  # sessão em 2 dias: só UM lembrete
    # pedido: "sessão em 2 dias recebe só 24h" — registra a chave real
    assert sent2 == ["24h"], f"sessão em 2 dias recebeu {sent2} texto={ob2[0]['text'] if ob2 else None}"


# --- Webhook de sessão paga -> WhatsApp em fila
def test_webhook_pro_session_paid_outbox(lawyer_h):
    slot = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=5)).replace(microsecond=0).isoformat()
    r = requests.post(f"{API}/pro/sessions", headers=lawyer_h, json={"client_name": "TEST93 Externo Souza", "cpf": "529.982.247-25", "email": "test_iter93_ext@example.com",
                                                                    "phone": "11987654321", "slot_start": slot, "billing": "PIX"}, timeout=60)
    assert r.status_code == 200, r.text
    s = r.json()
    C["sessions"].append(s["session_id"])
    ev = f"evt_TEST93_{uuid.uuid4().hex[:8]}"
    C["events"].append(ev)
    w = requests.post(f"{API}/webhooks/asaas", json={"id": ev, "event": "PAYMENT_RECEIVED", "payment": {"id": s["asaas_payment_id"], "value": s["value"], "status": "RECEIVED"}},
                      headers={"asaas-access-token": WEBHOOK_TOKEN}, timeout=60)
    assert w.status_code == 200, w.text
    ob = MDB.phone_outbox.find_one({"ref": f"pss:{s['session_id']}:pago"})
    assert ob and ob["status"] == "aguardando_whatsapp" and ob["phone"] == "5511987654321" and "/api/sessao/" in ob["text"]


# --- WhatsApp QR / instância
def test_whatsapp_qr_roles(admin_h, lawyer_h):
    for h in (admin_h, lawyer_h):
        r = requests.get(f"{API}/whatsapp/qr", headers=h, timeout=30)
        assert r.status_code == 200 and r.json() == {"configured": False, "connected": False, "qr": None}, r.text
    assert requests.get(f"{API}/whatsapp/qr", headers=login(*CLIENT), timeout=30).status_code == 403
    assert requests.get(f"{API}/whatsapp/qr", timeout=30).status_code == 401


def test_whatsapp_instance_put(admin_h, lawyer_h):
    body = {"instance_id": "TEST93instanceID", "instance_token": "TEST93instanceTOKEN"}
    assert requests.put(f"{API}/whatsapp/instance", headers=admin_h, json=body, timeout=30).json().get("detail") == "equipe_usa_configuracao"
    assert requests.put(f"{API}/whatsapp/instance", headers=lawyer_h, json={"instance_id": "x", "instance_token": "y"}, timeout=30).status_code == 422
    r = requests.put(f"{API}/whatsapp/instance", headers=lawyer_h, json=body, timeout=30)
    assert r.status_code == 200 and r.json() == {"ok": True}
    lw = MDB.lawyers.find_one({"lawyer_id": "lw_carlos_mendes"})
    assert lw["zapi_instance_id"] == "TEST93instanceID" and lw["zapi_instance_token"] == "TEST93instanceTOKEN"
    q = requests.get(f"{API}/whatsapp/qr", headers=lawyer_h, timeout=40)
    print("qr with fake instance:", q.status_code, q.text[:200])
    assert q.status_code in (200, 502)
    MDB.lawyers.update_one({"lawyer_id": "lw_carlos_mendes"}, {"$unset": {"zapi_instance_id": "", "zapi_instance_token": ""}})


# --- Concessão gera os boletos do pedido automatizado (pós)
def _pos_service(cli):
    r = requests.post(f"{API}/protocolo", headers=cli["h"], json={"modo": "pos", "gov_login": "52998224725", "gov_password": "TEST_senhaGov93", "consent": True}, timeout=60)
    assert r.status_code == 200, r.text
    C["prot"].append(r.json()["service_id"])
    assert not r.json().get("asaas_payment_id")
    return r.json()["service_id"]


def test_case_update_deferido_creates_boletos(admin_h):
    cli = new_client("TEST93 Concessao Case")
    sid = _pos_service(cli)
    r = requests.post(f"{API}/admin/clients/{cli['uid']}/case-update", headers=admin_h, json={"status": "deferido", "text": "TEST93"}, timeout=90)
    assert r.status_code == 200, r.text
    s = MDB.protocolo_service.find_one({"service_id": sid})
    assert s.get("granted_at") and s.get("asaas_payment_id") and s.get("asaas_installment_id") and s.get("invoice_url"), s
    g = requests.get(f"{API}/protocolo", headers=cli["h"], timeout=30).json()["service"]
    assert g.get("invoice_url") and "vault" not in g


def test_admin_concedido_endpoint(admin_h):
    cli = new_client("TEST93 Concessao Endpoint")
    sid = _pos_service(cli)
    r = requests.post(f"{API}/admin/protocolo/{cli['uid']}/concedido", headers=admin_h, timeout=90)
    assert r.status_code == 200 and r.json() == {"ok": True}, r.text
    s = MDB.protocolo_service.find_one({"service_id": sid})
    assert s.get("asaas_payment_id") and s.get("asaas_installment_id")
    pid = s["asaas_payment_id"]
    assert requests.post(f"{API}/admin/protocolo/{cli['uid']}/concedido", headers=admin_h, timeout=90).status_code == 200
    assert MDB.protocolo_service.find_one({"service_id": sid})["asaas_payment_id"] == pid  # idempotente
    assert MDB.cases.find_one({"user_id": cli["uid"]})["status"] == "deferido"
    assert requests.post(f"{API}/admin/protocolo/{cli['uid']}/concedido", headers=cli["h"], timeout=30).status_code in (401, 403)
    assert requests.post(f"{API}/admin/protocolo/user_naoexiste93/concedido", headers=admin_h, timeout=30).status_code == 404


# --- Procuração pelo Autentique
def test_procuracao_autentique(lawyer_h):
    cli = new_client("TEST93 Procuracao Autentique", lawyer=True)
    r = requests.post(f"{API}/lawyer/clients/{cli['uid']}/procuracao", headers=lawyer_h, timeout=60)
    assert r.status_code == 200, r.text
    pid = r.json()["proc_id"]
    C["procs"].append(pid)
    assert requests.post(f"{API}/procuracoes/{pid}/autentique", headers=lawyer_h, timeout=30).status_code in (403, 404, 409)
    a = requests.post(f"{API}/procuracoes/{pid}/autentique", headers=cli["h"], timeout=90)
    print("autentique:", a.status_code, a.text[:300])
    assert a.status_code in (200, 502), a.text
    if a.status_code == 502:
        assert a.json()["detail"] == "autentique_error"
        return
    link = a.json()["link"]
    assert link and link.startswith("http")
    b = requests.post(f"{API}/procuracoes/{pid}/autentique", headers=cli["h"], timeout=30)
    assert b.status_code == 200 and b.json()["link"] == link
    assert MDB.procuracoes.find_one({"proc_id": pid}).get("autentique_id")
    other = new_client("TEST93 Outro")
    assert requests.post(f"{API}/procuracoes/{pid}/autentique", headers=other["h"], timeout=30).status_code in (403, 404)


# --- Textos legais
@pytest.mark.parametrize("path", ["privacidade", "isencao", "termos"])
def test_legal_texts_clean(path):
    r = requests.get(f"{API}/{path}", headers={"X-Forwarded-Host": HOST}, timeout=30)
    assert r.status_code == 200
    t = r.text
    bad = [s for s in ("apoio administrativo", "Apoio administrativo", "Advogados conveniados", "advogados conveniados", "Indicar o benefício adequado", "localhost") if s in t]
    assert not bad, bad
