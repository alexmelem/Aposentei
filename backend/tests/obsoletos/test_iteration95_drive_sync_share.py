# Iteration 95: Google Drive da plataforma (sincroniza documentos do cliente + documentos gerados pelo advogado; compartilha só com equipe
# e profissional do cliente; remove acesso ao trocar advogado), drive_url em /lawyer/clients e /doctor/orders, privacidade, retest iter94.
import os
import subprocess
import sys
import time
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
DOCTOR = ("medico@aposentei.com", "Medico2026")
LAWYER_EMAIL = "advogado@aposentei.com"
START = dt.datetime.now(dt.timezone.utc)
C = {"procs": [], "docs": []}
S = {}


def login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {email}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}, r.json()["user"]["user_id"]


def wait_field(col, q, field, secs=60):
    for _ in range(secs // 2):
        d = MDB[col].find_one(q, {"_id": 0})
        if d and d.get(field):
            return d
        time.sleep(2)
    return MDB[col].find_one(q, {"_id": 0})


def run_share(uid):
    """Executa _drive_share_client do servidor (o mesmo passo que o loop _drive_share_once faz a cada 5 min)."""
    r = subprocess.run([sys.executable, "/app/backend/tests/iter95_share_run.py", uid], cwd="/app/backend", capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-800:]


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
    for did in C["docs"]:
        MDB.documents.delete_one({"doc_id": did})
    # o e-mail do advogado (sem conta Google) fica preso em drive_share_failed após desvincular: remove só essa chave criada pelo teste
    u = MDB.users.find_one({"email": CLIENT[0], "responsible_lawyer_id": None}, {"_id": 0, "drive_share_failed": 1})
    if u and LAWYER_EMAIL in (u.get("drive_share_failed") or {}):
        f = dict(u["drive_share_failed"]); f.pop(LAWYER_EMAIL)
        MDB.users.update_one({"email": CLIENT[0]}, {"$set": {"drive_share_failed": f}})


def test_drive_connected():
    g = MDB.app_settings.find_one({"key": "google"}, {"_id": 0})
    assert g and g.get("refresh_token") and g.get("drive_root_id")


def test_client_upload_goes_to_drive(teste_client):
    pdf = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
    r = requests.post(f"{API}/upload", headers=teste_client["h"], files={"file": ("TEST_iter95_rg.pdf", pdf, "application/pdf")}, data={"kind": "outros"}, timeout=60)
    assert r.status_code == 200, r.text
    did = r.json()["doc_id"]
    C["docs"].append(did)
    d = wait_field("documents", {"doc_id": did}, "drive_file_id", 40)
    assert d.get("drive_file_id"), f"documents.drive_file_id missing: {d}"
    assert (d.get("drive_link") or "").startswith("https://drive.google.com/")


def test_lawyer_doc_goes_to_drive_and_share(lawyer_h, teste_client):
    r = requests.post(f"{API}/lawyer/clients/{teste_client['uid']}/documentos", headers=lawyer_h, json={"tipo": "declaracao_residencia"}, timeout=180)
    assert r.status_code == 200, r.text
    pid = r.json()["proc_id"]
    C["procs"].append(pid)
    S["pid1"] = pid
    assert isinstance(r.json()["incompleto"], bool)
    p = wait_field("procuracoes", {"proc_id": pid}, "drive_file_id", 40)
    assert p.get("drive_file_id"), f"procuracoes.drive_file_id missing: {p}"
    assert p.get("tipo_label") == "Declaração de residência"
    u = MDB.users.find_one({"user_id": teste_client["uid"]}, {"_id": 0, "drive_shared": 1, "drive_share_failed": 1})
    shared, failed = u.get("drive_shared") or {}, u.get("drive_share_failed") or {}
    print("drive_shared:", list(shared), "drive_share_failed:", list(failed))
    assert LAWYER_EMAIL in shared or LAWYER_EMAIL in failed, "lawyer e-mail neither shared nor failed"
    assert "alexmelem@hotmail.com" in shared, "admin share lost"
    assert not (set(shared) & set(failed))


def test_lawyer_clients_drive_url(lawyer_h, teste_client):
    r = requests.get(f"{API}/lawyer/clients", headers=lawyer_h, timeout=30)
    assert r.status_code == 200
    row = next(x for x in r.json() if x["user_id"] == teste_client["uid"])
    folder = MDB.users.find_one({"user_id": teste_client["uid"]})["drive_folder_oauth"]
    assert row["drive_url"] == f"https://drive.google.com/drive/folders/{folder}"


def test_regenerate_same_tipo_replaces_pending(lawyer_h, teste_client):
    r = requests.post(f"{API}/lawyer/clients/{teste_client['uid']}/documentos", headers=lawyer_h, json={"tipo": "declaracao_residencia"}, timeout=180)
    assert r.status_code == 200, r.text
    C["procs"].append(r.json()["proc_id"])
    assert MDB.procuracoes.find_one({"proc_id": S["pid1"]}) is None
    n = MDB.procuracoes.count_documents({"user_id": teste_client["uid"], "tipo": "declaracao_residencia", "status": "aguardando_assinatura"})
    assert n == 1


def test_procuracao_sem_cpf_does_not_delete_pending(lawyer_h, teste_client):
    # cliente sem CPF: procuracao_create falha (400 cliente_sem_cpf); a procuração pendente anterior não pode sumir
    if MDB.users.find_one({"user_id": teste_client["uid"]}).get("cpf"):
        pytest.skip("teste client has CPF")
    pid = f"prc_test95_{uuid.uuid4().hex[:6]}"
    MDB.procuracoes.insert_one({"proc_id": pid, "user_id": teste_client["uid"], "lawyer_id": "lw_carlos_mendes", "status": "aguardando_assinatura", "tipo": None, "created_at": dt.datetime.utcnow()})
    C["procs"].append(pid)
    r = requests.post(f"{API}/lawyer/clients/{teste_client['uid']}/documentos", headers=lawyer_h, json={"tipo": "procuracao"}, timeout=60)
    print("procuracao sem cpf:", r.status_code, r.text)
    assert MDB.procuracoes.find_one({"proc_id": pid}) is not None, "pending procuração deleted although the new one was not created"


def test_procuracao_via_documentos(lawyer_h, teste_client):
    had = MDB.users.find_one({"user_id": teste_client["uid"]}).get("cpf")
    if not had:  # procuracao_create exige CPF: coloca o CPF de teste só durante este teste (a pasta do Drive já existe, não cria outra)
        MDB.users.update_one({"user_id": teste_client["uid"]}, {"$set": {"cpf": "52998224725"}})
    try:
        _procuracao_via_documentos(lawyer_h, teste_client)
    finally:
        if not had:
            MDB.users.update_one({"user_id": teste_client["uid"]}, {"$unset": {"cpf": ""}})


def _procuracao_via_documentos(lawyer_h, teste_client):
    r = requests.post(f"{API}/lawyer/clients/{teste_client['uid']}/documentos", headers=lawyer_h, json={"tipo": "procuracao"}, timeout=180)
    assert r.status_code == 200, r.text
    pid = r.json()["proc_id"]
    C["procs"].append(pid)
    assert isinstance(r.json().get("incompleto"), bool)
    p = MDB.procuracoes.find_one({"proc_id": pid})
    assert p["tipo_label"] == "Procuração" and p["tipo"] == "procuracao"
    r2 = requests.post(f"{API}/lawyer/clients/{teste_client['uid']}/documentos", headers=lawyer_h, json={"tipo": "procuracao"}, timeout=180)
    assert r2.status_code == 200
    C["procs"].append(r2.json()["proc_id"])
    pend = MDB.procuracoes.count_documents({"user_id": teste_client["uid"], "tipo": {"$in": [None, "procuracao"]}, "status": "aguardando_assinatura"})
    assert pend == 1


def test_unlink_lawyer_removes_share(teste_client):
    # simula que o advogado anterior tinha acesso (permissão falsa: o delete falha em silêncio e a entrada sai do drive_shared)
    MDB.users.update_one({"user_id": teste_client["uid"]}, {"$set": {"responsible_lawyer_id": None}})
    u = MDB.users.find_one({"user_id": teste_client["uid"]})
    MDB.users.update_one({"user_id": teste_client["uid"]}, {"$set": {"drive_shared": {**(u.get("drive_shared") or {}), "test_iter95_former@example.com": "fakeperm95"}}})
    run_share(teste_client["uid"])
    assert "test_iter95_former@example.com" not in (MDB.users.find_one({"user_id": teste_client["uid"]}).get("drive_shared") or {})
    u = MDB.users.find_one({"user_id": teste_client["uid"]}, {"_id": 0, "drive_shared": 1, "drive_share_failed": 1})
    assert LAWYER_EMAIL not in (u.get("drive_shared") or {})
    assert LAWYER_EMAIL not in (u.get("drive_share_failed") or {})
    assert "alexmelem@hotmail.com" in (u.get("drive_shared") or {})
    MDB.users.update_one({"user_id": teste_client["uid"]}, {"$set": {"responsible_lawyer_id": "lw_carlos_mendes"}})


def test_doctor_orders_drive_url():
    h, _ = login(*DOCTOR)
    r = requests.get(f"{API}/doctor/orders", headers=h, timeout=30)
    assert r.status_code == 200
    rows = r.json()
    assert all("drive_url" in o for o in rows)
    for o in rows:
        if o["drive_url"]:
            assert o["drive_url"].startswith("https://drive.google.com/drive/folders/")
    print("orders", len(rows), "with drive_url", sum(1 for o in rows if o["drive_url"]))


def test_privacidade_drive():
    r = requests.get(f"{API}/privacidade", timeout=30)
    assert r.status_code == 200
    assert "Google Drive da plataforma" in r.text


def test_lawyer_clients_requires_lawyer(teste_client):
    r = requests.get(f"{API}/lawyer/clients", headers=teste_client["h"], timeout=30)
    assert r.status_code in (401, 403)
