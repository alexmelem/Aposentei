# Iter 69: retest of med-chat fixes (exam-requests status, patient field privacy, doctor orders filter, refunded access, med-folder deleted_at, copy)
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
STATE = "/tmp/iter69_state.json"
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
    st = {"users": [], "orders": [], "docs": []}
    email = f"test_mc69_{uuid.uuid4().hex[:6]}@test.com"
    r = requests.post(f"{BASE_URL}/api/auth/signup", json={"email": email, "password": "Teste123!", "name": "TEST_Paciente69", "phone": "11987654321"})
    assert r.status_code == 200, r.text
    st["users"].append({"email": email, "user_id": r.json()["user"]["user_id"]})
    st["patient_email"] = email
    ptok = r.json()["session_token"]
    doc = db.users.find_one({"email": "medico@aposentei.com"}, {"_id": 0, "doctor_id": 1})
    orders = {}
    for key in ("pago", "agendado", "laudo_assinando", "laudo_enviado", "medico_pago", "expirado", "reembolsado_nomsg", "reembolsado_msg"):
        status = key.split("_nomsg")[0].split("_msg")[0] if key.startswith("reembolsado") else key
        oid = f"ld_test69{uuid.uuid4().hex[:6]}"
        db.laudo_orders.insert_one({"order_id": oid, "user_id": st["users"][0]["user_id"], "client_name": f"TEST_Paciente69 {key}", "doctor_id": doc["doctor_id"],
                                    "doctor_name": "Dr. Teste", "price": 150, "status": status, "created_at": datetime.now(timezone.utc),
                                    "patient_consent_at": datetime.now(timezone.utc)})
        orders[key] = oid
        st["orders"].append(oid)
    db.med_messages.insert_one({"msg_id": f"mm_test69{uuid.uuid4().hex[:6]}", "order_id": orders["reembolsado_msg"], "user_id": st["users"][0]["user_id"],
                                "doctor_id": doc["doctor_id"], "sender": "paciente", "sender_name": "TEST", "text": "TEST_msg", "created_at": datetime.now(timezone.utc)})
    json.dump(st, open(STATE, "w"))
    return {"st": st, "o": orders, "p": ptok, "doc": _login("medico@aposentei.com", "Medico2026"), "adm": _login("equipe@inssfacil.com", "EquipeINSS2026")}


# 1) exam-requests accepts active statuses, 409 on closed
@pytest.mark.parametrize("key,code", [("pago", 200), ("agendado", 200), ("laudo_assinando", 200), ("laudo_enviado", 409), ("medico_pago", 409)])
def test_exam_request_status(ctx, key, code):
    r = requests.post(f"{BASE_URL}/api/doctor/orders/{ctx['o'][key]}/exam-requests", headers=H(ctx["doc"]), json={"text": "TEST_Raio X coluna"})
    assert r.status_code == code, (key, r.text)
    if code == 409:
        assert r.json()["detail"] == "status_invalido"
    else:
        msgs = requests.get(f"{BASE_URL}/api/med-chat/{ctx['o'][key]}", headers=H(ctx["p"])).json()["messages"]
        m = next(m for m in msgs if m.get("request_id") == r.json()["request_id"])
        assert "Foto, Galeria ou Exame" in m["text"]


def test_exam_request_notification_copy(ctx, db):
    n = db.notifications.find_one({"user_id": ctx["st"]["users"][0]["user_id"], "title": "O médico pediu um exame"}, {"_id": 0})
    assert n, "notification not created"
    body = json.dumps(n, default=str)
    assert "chat" in body and "Foto, Galeria ou Exame" in body, body


# 2) patient does not see laudo_text/autentique_link; conclusion only when closed
def test_patient_privacy(ctx, db):
    oid = ctx["o"]["laudo_assinando"]
    db.laudo_orders.update_one({"order_id": oid}, {"$set": {"laudo_text": "TEST_rascunho", "autentique_link": "https://example.com/TEST_sign", "laudo_conclusion": "favoravel"}})
    p = requests.get(f"{BASE_URL}/api/med-chat/{oid}", headers=H(ctx["p"])).json()["order"]
    for k in ("laudo_text", "autentique_link", "laudo_conclusion"):
        assert k not in p, (k, p)
    for tk in ("doc", "adm"):
        o = requests.get(f"{BASE_URL}/api/med-chat/{oid}", headers=H(ctx[tk])).json()["order"]
        assert o["laudo_text"] == "TEST_rascunho" and o["autentique_link"].endswith("TEST_sign") and o["laudo_conclusion"] == "favoravel"
    for key in ("laudo_enviado", "medico_pago"):
        cid = ctx["o"][key]
        db.laudo_orders.update_one({"order_id": cid}, {"$set": {"laudo_text": "TEST_final", "autentique_link": "https://example.com/x", "laudo_conclusion": "desfavoravel"}})
        p = requests.get(f"{BASE_URL}/api/med-chat/{cid}", headers=H(ctx["p"])).json()["order"]
        assert p.get("laudo_conclusion") == "desfavoravel" and "laudo_text" not in p and "autentique_link" not in p


# 4) doctor orders list + refunded access
def test_doctor_orders_filter(ctx):
    rows = requests.get(f"{BASE_URL}/api/doctor/orders", headers=H(ctx["doc"])).json()
    ids = {r["order_id"]: r for r in rows}
    assert ctx["o"]["expirado"] not in ids
    assert ctx["o"]["pago"] in ids and ids[ctx["o"]["pago"]]["active"] is True
    print("REEMB_NOMSG_IN_LIST", ctx["o"]["reembolsado_nomsg"] in ids, "REEMB_MSG_IN_LIST", ctx["o"]["reembolsado_msg"] in ids)


def test_refunded_access(ctx):
    assert requests.get(f"{BASE_URL}/api/med-chat/{ctx['o']['reembolsado_nomsg']}", headers=H(ctx["doc"])).status_code == 404
    assert requests.get(f"{BASE_URL}/api/med-chat/{ctx['o']['expirado']}", headers=H(ctx["doc"])).status_code == 404
    r = requests.get(f"{BASE_URL}/api/med-chat/{ctx['o']['reembolsado_msg']}", headers=H(ctx["doc"]))
    assert r.status_code == 200 and r.json()["active"] is False and r.json()["can_send"] is False
    assert requests.get(f"{BASE_URL}/api/med-chat/{ctx['o']['reembolsado_msg']}", headers=H(ctx["p"])).status_code == 200


# 5) med-folder refuses deleted documents
def test_folder_deleted_doc(ctx, db):
    oid = ctx["o"]["pago"]
    r = requests.post(f"{BASE_URL}/api/med-chat/{oid}/files", headers=H(ctx["p"]), files={"file": ("TEST_del69.png", PNG, "image/png")}, data={"kind": "foto_paciente"})
    assert r.status_code == 200, r.text
    did = r.json()["doc_id"]
    ctx["st"]["docs"].append(did)
    json.dump(ctx["st"], open(STATE, "w"))
    fl = requests.post(f"{BASE_URL}/api/med-chat/{oid}/folder-link", headers=H(ctx["doc"])).json()["url"]
    assert requests.get(f"{fl}/{did}").status_code == 200
    db.documents.update_one({"doc_id": did}, {"$set": {"deleted_at": datetime.now(timezone.utc)}})
    assert requests.get(f"{fl}/{did}").status_code == 404
    assert "TEST_del69.png" not in requests.get(fl).text
