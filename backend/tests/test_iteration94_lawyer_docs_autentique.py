# Iteration 94: retest iter93 (Autentique da procuração com link assina.ae sem duplicar; lembrete 3d só entre 48h e 3 dias),
# documentos do pedido gerados por IA (POST /lawyer/clients/{id}/documentos) e QUIZ_PROMPT (deficiência LC 142/2013).
import os
import re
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
MDB = MongoClient(_env("/app/backend/.env", "MONGO_URL"))[_env("/app/backend/.env", "DB_NAME")]
LAWYER = ("advogado@aposentei.com", "Advogado2026")
CLIENT = ("teste@inssfacil.com", "teste123")
START = dt.datetime.now(dt.timezone.utc)
C = {"users": [], "sessions": [], "procs": [], "appts": []}


def login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {email}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}, r.json()["user"]["user_id"]


@pytest.fixture(scope="module")
def lawyer_h():
    return login(*LAWYER)[0]


@pytest.fixture(scope="module")
def teste_client():
    h, uid = login(*CLIENT)
    orig = MDB.users.find_one({"user_id": uid}, {"_id": 0, "responsible_lawyer_id": 1})
    MDB.users.update_one({"user_id": uid}, {"$set": {"responsible_lawyer_id": "lw_carlos_mendes"}})
    yield {"h": h, "uid": uid}
    MDB.users.update_one({"user_id": uid}, {"$set": {"responsible_lawyer_id": (orig or {}).get("responsible_lawyer_id")}})
    MDB.notifications.delete_many({"user_id": uid, "created_at": {"$gte": START.replace(tzinfo=None)}, "title": {"$in": ["Documento para assinar", "Procuração para assinar"]}})


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for pid in C["procs"]:
        MDB.procuracoes.delete_one({"proc_id": pid})
    for sid in C["sessions"]:
        MDB.pro_sessions.delete_one({"session_id": sid})
        MDB.phone_outbox.delete_many({"ref": {"$regex": f"^pss:{sid}"}})
    for aid in C["appts"]:
        MDB.appointments.delete_one({"appointment_id": aid})
    for uid in C["users"]:
        for col in ("consents", "notifications", "procuracoes", "user_sessions", "phone_outbox"):
            MDB[col].delete_many({"user_id": uid})
        MDB.users.delete_one({"user_id": uid})


def new_client(name="TEST94 Cliente Souza", lawyer=False):
    email = f"test_iter94_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "TestSenha123", "name": name, "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    uid = r.json()["user"]["user_id"]
    C["users"].append(uid)
    if lawyer:
        MDB.users.update_one({"user_id": uid}, {"$set": {"cpf": "52998224725", "responsible_lawyer_id": "lw_carlos_mendes", "responsible_lawyer_name": "Carlos Mendes", "lawyer_source": "mural"}})
    return {"uid": uid, "h": {"Authorization": f"Bearer {r.json()['session_token']}"}}


def _ins_session(delta):
    sid = f"pss_test94_{uuid.uuid4().hex[:8]}"
    now = dt.datetime.now(dt.timezone.utc)
    C["sessions"].append(sid)
    MDB.pro_sessions.insert_one({"session_id": sid, "token": uuid.uuid4().hex, "status": "pago", "pro_kind": "lawyer", "pro_id": "lw_carlos_mendes",
                                 "pro_name": "Carlos Mendes", "client_name": "TEST94 Externo", "client_email": "test_iter94_rem@example.com",
                                 "client_phone": "11987654321", "slot_start": now + delta, "value": 200, "created_at": now})
    return sid


# --- Lembretes: 3d só entre 48h e 3 dias
def test_session_reminders_3d_window():
    cli = new_client("TEST94 Reuniao")
    s2d, s60h, s20h = _ins_session(dt.timedelta(days=2)), _ins_session(dt.timedelta(hours=60)), _ins_session(dt.timedelta(hours=20))
    aid = f"appt_test94_{uuid.uuid4().hex[:8]}"
    C["appts"].append(aid)
    MDB.appointments.insert_one({"appointment_id": aid, "user_id": cli["uid"], "lawyer_name": "Carlos Mendes", "status": "agendado",
                                 "scheduled_at": dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=2), "reminder_sent_at": None})
    r = subprocess.run([sys.executable, "/app/backend/tests/run_session_reminders.py"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    g = lambda sid: MDB.pro_sessions.find_one({"session_id": sid})
    a, b, c = g(s2d), g(s60h), g(s20h)
    print("2d", a.get("reminder_3d_at"), a.get("reminder_24h_at"), "| 60h", b.get("reminder_3d_at"), b.get("reminder_24h_at"), "| 20h", c.get("reminder_3d_at"), c.get("reminder_24h_at"))
    assert a.get("reminder_3d_at") is None and a.get("reminder_24h_at") is None
    assert b.get("reminder_3d_at") is not None and b.get("reminder_24h_at") is None
    assert c.get("reminder_24h_at") is not None and c.get("reminder_3d_at") is None
    ap = MDB.appointments.find_one({"appointment_id": aid})
    assert ap.get("reminder_3d_at") is None and ap.get("reminder_24h_at") is None


# --- Autentique da procuração: link https://assina.ae/ e idempotente
def test_procuracao_autentique_link_idempotent(lawyer_h):
    cli = new_client("TEST94 Procuracao Autentique", lawyer=True)
    r = requests.post(f"{API}/lawyer/clients/{cli['uid']}/documentos", headers=lawyer_h, json={"tipo": "procuracao"}, timeout=60)
    assert r.status_code == 200, r.text
    print("procuracao via documentos:", r.json())
    pid = r.json()["proc_id"]
    C["procs"].append(pid)
    a = requests.post(f"{API}/procuracoes/{pid}/autentique", headers=cli["h"], timeout=90)
    print("autentique:", a.status_code, a.text[:300])
    assert a.status_code == 200, a.text
    link = a.json()["link"]
    assert link and link.startswith("https://assina.ae/"), link
    aid = MDB.procuracoes.find_one({"proc_id": pid})["autentique_id"]
    b = requests.post(f"{API}/procuracoes/{pid}/autentique", headers=cli["h"], timeout=30)
    assert b.status_code == 200 and b.json()["link"] == link
    assert MDB.procuracoes.find_one({"proc_id": pid})["autentique_id"] == aid
    # polling must not mark as signed (nobody signed yet)
    p = subprocess.run([sys.executable, "-c", "import asyncio,os,sys;sys.path.insert(0,'/app/backend');os.chdir('/app/backend');import server;asyncio.run(server._proc_autentique_poll_once())"], capture_output=True, text=True, timeout=180)
    assert p.returncode == 0, p.stderr[-1500:]
    assert MDB.procuracoes.find_one({"proc_id": pid})["status"] == "aguardando_assinatura"


# --- Documentos do pedido gerados por IA
DOC_TYPES = ["termo_representacao", "declaracao_acumulacao", "autodeclaracao_rural", "declaracao_residencia", "declaracao_pcd"]


@pytest.mark.parametrize("tipo", DOC_TYPES)
def test_lawyer_doc_create(lawyer_h, teste_client, tipo):
    r = requests.post(f"{API}/lawyer/clients/{teste_client['uid']}/documentos", headers=lawyer_h, json={"tipo": tipo}, timeout=150)
    print(tipo, r.status_code, r.text[:200])
    assert r.status_code == 200, r.text
    d = r.json()
    C["procs"].append(d["proc_id"])
    assert d["status"] == "aguardando_assinatura" and isinstance(d["incompleto"], bool)
    rows = requests.get(f"{API}/procuracoes", headers=lawyer_h, params={"client_id": teste_client["uid"]}, timeout=30).json()
    row = next(x for x in rows if x["proc_id"] == d["proc_id"])
    assert row["tipo"] == tipo and row["tipo_label"] and row["status"] == "aguardando_assinatura"
    mine = requests.get(f"{API}/procuracoes", headers=teste_client["h"], timeout=30).json()
    assert any(x["proc_id"] == d["proc_id"] and x.get("tipo_label") == row["tipo_label"] for x in mine)


def test_lawyer_doc_pdf_and_autentique(teste_client):
    pid = next((p for p in C["procs"] if MDB.procuracoes.find_one({"proc_id": p, "tipo": "declaracao_residencia"})), None)
    if not pid:
        pytest.skip("doc not created")
    r = requests.get(f"{API}/procuracoes/{pid}/pdf", headers=teste_client["h"], timeout=30)
    assert r.status_code == 200 and r.content[:4] == b"%PDF", r.status_code
    a = requests.post(f"{API}/procuracoes/{pid}/autentique", headers=teste_client["h"], timeout=90)
    print("doc autentique:", a.status_code, a.text[:200])
    assert a.status_code == 200 and (a.json().get("link") or "").startswith("https://assina.ae/")


def test_lawyer_doc_invalid_tipo(lawyer_h, teste_client):
    r = requests.post(f"{API}/lawyer/clients/{teste_client['uid']}/documentos", headers=lawyer_h, json={"tipo": "TEST_invalido"}, timeout=30)
    assert r.status_code == 400 and r.json()["detail"] == "tipo_invalido"


def test_lawyer_doc_other_lawyer_client_404(lawyer_h):
    cli = new_client("TEST94 Sem Advogado")
    MDB.users.update_one({"user_id": cli["uid"]}, {"$set": {"responsible_lawyer_id": "lw_TEST94_outro"}})
    r = requests.post(f"{API}/lawyer/clients/{cli['uid']}/documentos", headers=lawyer_h, json={"tipo": "declaracao_residencia"}, timeout=60)
    assert r.status_code == 404, r.text
    assert MDB.procuracoes.count_documents({"user_id": cli["uid"]}) == 0


def test_lawyer_doc_client_forbidden(teste_client):
    r = requests.post(f"{API}/lawyer/clients/{teste_client['uid']}/documentos", headers=teste_client["h"], json={"tipo": "declaracao_residencia"}, timeout=30)
    assert r.status_code in (401, 403)


# --- QUIZ_PROMPT
def test_quiz_prompt_content():
    src = open("/app/backend/server.py", encoding="utf-8").read()
    m = re.search(r"QUIZ_PROMPT = \((.*?)\n\)\n", src, re.S)
    assert m
    p = m.group(1)
    for s in ("DEFICIÊNCIA (LC 142/2013)", "regras_cumpridas", "valor_estimado", "data_requisitos", "deficiencia_desde"):
        assert s in p, s
