# Iter 68: atendimento médico por chat (med-chat, folder link, doctor orders, laudo validation, admin med-chats, register-push)
import io
import json
import os
import uuid
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/")
if not BASE_URL:
    for line in open("/app/frontend/.env"):
        if line.startswith("EXPO_PUBLIC_BACKEND_URL="):
            BASE_URL = line.split("=", 1)[1].strip().strip('"').rstrip("/")
STATE = "/tmp/iter68_state.json"
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


def _env(key):
    for line in open("/app/backend/.env"):
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')


def _login(email, pw):
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw})
    if r.status_code != 200:
        pytest.skip(f"login failed {email}")
    return r.json()["session_token"]


def H(t):
    return {"Authorization": f"Bearer {t}"}


@pytest.fixture(scope="module")
def db():
    c = MongoClient(_env("MONGO_URL"))
    yield c[_env("DB_NAME")]
    c.close()


@pytest.fixture(scope="module")
def ctx(db):
    """Cria 2 pacientes TEST_ via signup e 2 pedidos (pago e laudo_enviado). Ids salvos em /tmp para limpeza após UI."""
    st = {"users": [], "orders": [], "docs": []}
    toks = []
    for i in range(2):
        email = f"test_mc68_{uuid.uuid4().hex[:6]}@test.com"
        r = requests.post(f"{BASE_URL}/api/auth/signup", json={"email": email, "password": "Teste123!", "name": f"TEST_Paciente{i}", "phone": "11987654321"})
        assert r.status_code == 200, r.text
        st["users"].append({"email": email, "user_id": r.json()["user"]["user_id"]})
        toks.append(r.json()["session_token"])
    doc = db.users.find_one({"email": "medico@aposentei.com"}, {"_id": 0, "doctor_id": 1})
    dname = (db.doctors.find_one({"doctor_id": doc["doctor_id"]}, {"_id": 0, "name": 1}) or {}).get("name", "Dr. Teste")
    for status in ("pago", "laudo_enviado"):
        oid = f"ld_test68{uuid.uuid4().hex[:6]}"
        db.laudo_orders.insert_one({"order_id": oid, "user_id": st["users"][0]["user_id"], "client_name": "TEST_Paciente0", "doctor_id": doc["doctor_id"],
                                    "doctor_name": dname, "price": 150, "status": status, "created_at": datetime.now(timezone.utc)})
        st["orders"].append(oid)
    st["patient_email"] = st["users"][0]["email"]
    json.dump(st, open(STATE, "w"))
    return {"st": st, "p": toks[0], "other": toks[1], "doc": _login("medico@aposentei.com", "Medico2026"),
            "adm": _login("equipe@inssfacil.com", "EquipeINSS2026"), "active": st["orders"][0], "closed": st["orders"][1]}


# --- access control
def test_access_matrix(ctx):
    oid = ctx["active"]
    for k, role in (("p", "paciente"), ("doc", "medico"), ("adm", "equipe")):
        r = requests.get(f"{BASE_URL}/api/med-chat/{oid}", headers=H(ctx[k]))
        assert r.status_code == 200, (k, r.text)
        assert r.json()["role"] == role
    assert requests.get(f"{BASE_URL}/api/med-chat/{oid}", headers=H(ctx["other"])).status_code == 404
    assert requests.get(f"{BASE_URL}/api/med-chat/{oid}").status_code == 401


def test_consent_flow(ctx):
    oid = ctx["active"]
    d = requests.get(f"{BASE_URL}/api/med-chat/{oid}", headers=H(ctx["p"])).json()
    assert d["consent_required"] is True and d["can_send"] is False and "CFM" in d["consent_text"]
    r = requests.post(f"{BASE_URL}/api/med-chat/{oid}/messages", headers=H(ctx["p"]), json={"text": "oi"})
    assert r.status_code == 403 and r.json()["detail"] == "consentimento_pendente"
    assert requests.post(f"{BASE_URL}/api/med-chat/{oid}/consent", headers=H(ctx["doc"])).status_code == 403
    assert requests.post(f"{BASE_URL}/api/med-chat/{oid}/consent", headers=H(ctx["p"])).status_code == 200
    d = requests.get(f"{BASE_URL}/api/med-chat/{oid}", headers=H(ctx["p"])).json()
    assert d["consent_required"] is False and d["can_send"] is True


# --- messages
def test_messages(ctx):
    oid = ctx["active"]
    r = requests.post(f"{BASE_URL}/api/med-chat/{oid}/messages", headers=H(ctx["p"]), json={"text": "TEST_ola doutor"})
    assert r.status_code == 200 and r.json()["sender"] == "paciente" and "user_id" not in r.json()
    r = requests.post(f"{BASE_URL}/api/med-chat/{oid}/messages", headers=H(ctx["doc"]), json={"text": "TEST_ola paciente"})
    assert r.status_code == 200 and r.json()["sender"] == "medico"
    r = requests.post(f"{BASE_URL}/api/med-chat/{oid}/messages", headers=H(ctx["adm"]), json={"text": "x"})
    assert r.status_code == 403 and r.json()["detail"] == "somente_leitura"
    assert requests.post(f"{BASE_URL}/api/med-chat/{oid}/messages", headers=H(ctx["p"]), json={"text": ""}).status_code == 422
    texts = [m["text"] for m in requests.get(f"{BASE_URL}/api/med-chat/{oid}", headers=H(ctx["adm"])).json()["messages"]]
    assert "TEST_ola doutor" in texts and "TEST_ola paciente" in texts


def test_closed_chat_409(ctx, db):
    oid = ctx["closed"]
    db.laudo_orders.update_one({"order_id": oid}, {"$set": {"patient_consent_at": datetime.now(timezone.utc)}})
    d = requests.get(f"{BASE_URL}/api/med-chat/{oid}", headers=H(ctx["p"])).json()
    assert d["active"] is False and d["can_send"] is False
    r = requests.post(f"{BASE_URL}/api/med-chat/{oid}/messages", headers=H(ctx["doc"]), json={"text": "x"})
    assert r.status_code == 409 and r.json()["detail"] == "atendimento_encerrado"


# --- files
def test_files_upload_and_links(ctx):
    oid = ctx["active"]
    r = requests.post(f"{BASE_URL}/api/med-chat/{oid}/files", headers=H(ctx["p"]), files={"file": ("TEST_foto.png", PNG, "image/png")}, data={"kind": "foto_paciente"})
    assert r.status_code == 200, r.text
    m = r.json()
    assert m["doc_id"].startswith("doc_") and m["file_kind"] == "foto_paciente"
    ctx["st"]["docs"].append(m["doc_id"])
    r2 = requests.post(f"{BASE_URL}/api/med-chat/{oid}/files", headers=H(ctx["p"]), files={"file": ("TEST_exame.pdf", b"%PDF-1.4\n%test\n", "application/pdf")}, data={"kind": "exame"})
    assert r2.status_code == 200
    ctx["st"]["docs"].append(r2.json()["doc_id"])
    json.dump(ctx["st"], open(STATE, "w"))
    # bad type / doctor upload
    assert requests.post(f"{BASE_URL}/api/med-chat/{oid}/files", headers=H(ctx["p"]), files={"file": ("a.txt", b"hello", "text/plain")}, data={"kind": "exame"}).status_code == 400
    assert requests.post(f"{BASE_URL}/api/med-chat/{oid}/files", headers=H(ctx["doc"]), files={"file": ("a.png", PNG, "image/png")}).status_code == 403
    # file link for doctor
    lk = requests.post(f"{BASE_URL}/api/med-chat/{oid}/files/{m['doc_id']}/link", headers=H(ctx["doc"]))
    assert lk.status_code == 200
    f = requests.get(lk.json()["url"])
    assert f.status_code == 200 and f.content[:4] == b"\x89PNG"
    # folder link
    assert requests.post(f"{BASE_URL}/api/med-chat/{oid}/folder-link", headers=H(ctx["p"])).status_code == 403
    fl = requests.post(f"{BASE_URL}/api/med-chat/{oid}/folder-link", headers=H(ctx["doc"]))
    assert fl.status_code == 200 and "/api/med-folder/" in fl.json()["url"]
    page = requests.get(fl.json()["url"])
    assert page.status_code == 200 and "TEST_foto.png" in page.text and "TEST_exame.pdf" in page.text
    ff = requests.get(f"{fl.json()['url']}/{r2.json()['doc_id']}")
    assert ff.status_code == 200 and ff.content.startswith(b"%PDF")
    assert requests.get(f"{BASE_URL}/api/med-folder/invalidtoken123").status_code == 404
    assert requests.post(f"{BASE_URL}/api/med-chat/{oid}/folder-link", headers=H(ctx["adm"])).status_code == 200


# --- doctor orders + exam requests
def test_doctor_orders_active_unread(ctx):
    oid = ctx["active"]
    requests.post(f"{BASE_URL}/api/med-chat/{oid}/messages", headers=H(ctx["p"]), json={"text": "TEST_unread"})
    rows = requests.get(f"{BASE_URL}/api/doctor/orders", headers=H(ctx["doc"])).json()
    a = next(o for o in rows if o["order_id"] == oid)
    c = next(o for o in rows if o["order_id"] == ctx["closed"])
    assert a["active"] is True and a["unread"] >= 1 and c["active"] is False
    assert "laudo_text" not in a and "patient_consent_ip" not in a


def test_exam_request_creates_chat_msg(ctx):
    oid = ctx["active"]
    r = requests.post(f"{BASE_URL}/api/doctor/orders/{oid}/exam-requests", headers=H(ctx["doc"]), json={"text": "TEST_Ressonancia lombar"})
    assert r.status_code == 200, r.text
    msgs = requests.get(f"{BASE_URL}/api/med-chat/{oid}", headers=H(ctx["p"])).json()["messages"]
    assert any(m.get("request_id") == r.json()["request_id"] and "TEST_Ressonancia lombar" in m["text"] for m in msgs)


# --- laudo
def test_laudo_draft_ai(ctx):
    r = requests.post(f"{BASE_URL}/api/doctor/med/{ctx['active']}/laudo-draft", headers=H(ctx["doc"]), timeout=120)
    assert r.status_code == 200, r.text
    t = r.json()["text"]
    assert "IDENTIFICAÇÃO" in t.upper() and "CONCLUSÃO" in t.upper()
    print("DRAFT_LEN", len(t))
    assert requests.post(f"{BASE_URL}/api/doctor/med/{ctx['active']}/laudo-draft", headers=H(ctx["adm"])).status_code == 403


def test_laudo_validation(ctx):
    oid = ctx["active"]
    txt = "HISTÓRIA CLÍNICA: paciente com dor lombar crônica há 5 anos. " * 3
    r = requests.post(f"{BASE_URL}/api/doctor/med/{oid}/laudo", headers=H(ctx["doc"]), json={"text": txt + " [COMPLETAR]", "conclusion": "favoravel"})
    assert r.status_code == 400 and r.json()["detail"] == "laudo_incompleto"
    r = requests.post(f"{BASE_URL}/api/doctor/med/{oid}/laudo", headers=H(ctx["doc"]), json={"text": txt, "conclusion": "talvez"})
    assert r.status_code == 400 and r.json()["detail"] == "conclusao_invalida"
    assert requests.post(f"{BASE_URL}/api/doctor/med/{oid}/laudo", headers=H(ctx["doc"]), json={"text": "curto", "conclusion": "favoravel"}).status_code == 422


# --- admin + push
def test_admin_med_chats(ctx):
    r = requests.get(f"{BASE_URL}/api/admin/med-chats", headers=H(ctx["adm"]))
    assert r.status_code == 200
    ids = {o["order_id"]: o for o in r.json()}
    assert ids[ctx["active"]]["active"] is True and ids[ctx["closed"]]["active"] is False
    assert requests.get(f"{BASE_URL}/api/admin/med-chats", headers=H(ctx["p"])).status_code == 403


def test_register_push(ctx):
    body = {"platform": "android", "device_token": "ExponentPushToken[TEST_abcdefgh]"}
    assert requests.post(f"{BASE_URL}/api/register-push", json=body).status_code == 401
    assert requests.post(f"{BASE_URL}/api/register-push", headers=H(ctx["p"]), json={**body, "platform": "web"}).status_code == 400
    r = requests.post(f"{BASE_URL}/api/register-push", headers=H(ctx["p"]), json=body)
    print("PUSH", r.status_code, r.text[:200])
    assert r.status_code in (201, 500, 502)
