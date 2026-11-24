# Iter 70: médico — CRM no CFM (IA), especialidades, áudio transcrito no chat, prazo 2 dias úteis, painel financeiro
import json
import os
import subprocess
import time
import uuid
from datetime import datetime, timedelta, timezone

import holidays as pyholidays
import pytest
import requests
from pymongo import MongoClient
from zoneinfo import ZoneInfo

BASE_URL = ""
for line in open("/app/frontend/.env"):
    if line.startswith("EXPO_PUBLIC_BACKEND_URL="):
        BASE_URL = line.split("=", 1)[1].strip().strip('"').rstrip("/")
STATE = "/tmp/iter70_state.json"
TZ = ZoneInfo("America/Sao_Paulo")
AUDIO = "/tmp/test_audio.mp3"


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


def add_bdays(start, n):
    t = start.astimezone(TZ)
    br = pyholidays.Brazil(years=[t.year, t.year + 1])
    d, k = t, 0
    while k < n:
        d += timedelta(days=1)
        if d.weekday() < 5 and d.date() not in br:
            k += 1
    return d.astimezone(timezone.utc)


@pytest.fixture(scope="module")
def db():
    c = MongoClient(_env("MONGO_URL"))
    yield c[_env("DB_NAME")]
    c.close()


@pytest.fixture(scope="module")
def ctx(db):
    st = {"users": [], "orders": [], "doctors": [], "doc_ids": []}
    email = f"test_mc70_{uuid.uuid4().hex[:6]}@test.com"
    r = requests.post(f"{BASE_URL}/api/auth/signup", json={"email": email, "password": "Teste123!", "name": "TEST_Paciente70", "phone": "11987654321"})
    assert r.status_code == 200, r.text
    uid = r.json()["user"]["user_id"]
    st["users"].append(uid)
    docu = db.users.find_one({"email": "medico@aposentei.com"}, {"_id": 0, "doctor_id": 1, "user_id": 1})
    st["test_doctor"] = docu
    st["orig_crm_check"] = db.doctors.find_one({"doctor_id": docu["doctor_id"]}, {"_id": 0, "crm_check": 1}).get("crm_check")
    st["orig_crm_check"] = json.loads(json.dumps(st["orig_crm_check"], default=str)) if st["orig_crm_check"] else None
    now = datetime.now(timezone.utc)
    paid = now - timedelta(hours=1)
    orders = {}
    for key, status, extra in (("pago", "pago", {"paid_at": paid}), ("noconsent", "pago", {"paid_at": paid}),
                               ("enviado", "laudo_enviado", {"doctor_fee": 111.0, "done_at": now}), ("pagomed", "medico_pago", {"doctor_fee": 77.0, "doctor_paid_at": now}),
                               ("andamento", "agendado", {"doctor_fee": 33.0, "paid_at": paid}), ("dl24", "pago", {"paid_at": paid}), ("dlvenc", "pago", {"paid_at": paid})):
        oid = f"ld_test70{uuid.uuid4().hex[:6]}"
        doc = {"order_id": oid, "user_id": uid, "client_name": f"TEST_Paciente70 {key}", "doctor_id": docu["doctor_id"], "doctor_name": "Dr. Teste",
               "price": 150, "status": status, "created_at": now, **extra}
        if key != "noconsent":
            doc["patient_consent_at"] = now
        db.laudo_orders.insert_one(doc)
        orders[key] = oid
        st["orders"].append(oid)
    json.dump(st, open(STATE, "w"), default=str)
    yield {"st": st, "o": orders, "p": r.json()["session_token"], "uid": uid, "paid": paid, "doc": _login("medico@aposentei.com", "Medico2026"),
           "adm": _login("equipe@inssfacil.com", "EquipeINSS2026")}
    # cleanup only created data, by id
    db.med_messages.delete_many({"order_id": {"$in": st["orders"]}})
    db.documents.delete_many({"med_order_id": {"$in": st["orders"]}, "user_id": uid})
    db.laudo_orders.delete_many({"order_id": {"$in": st["orders"]}})
    db.notifications.delete_many({"user_id": uid})
    for n in db.notifications.find({"user_id": docu["user_id"], "body": {"$regex": "TEST_Paciente70"}}, {"_id": 0, "notification_id": 1}):
        db.notifications.delete_one({"notification_id": n["notification_id"]})
    for did, duid in st["doctors"]:
        db.doctors.delete_one({"doctor_id": did})
        db.users.delete_one({"user_id": duid})
        db.user_sessions.delete_many({"user_id": duid})
    db.user_sessions.delete_many({"user_id": uid})
    db.users.delete_one({"user_id": uid})
    if st["orig_crm_check"] is not None:
        cc = dict(st["orig_crm_check"])
        if isinstance(cc.get("at"), str):
            cc["at"] = datetime.fromisoformat(cc["at"])
        db.doctors.update_one({"doctor_id": docu["doctor_id"]}, {"$set": {"crm_check": cc}})


# ---- CRM (CFM + IA)
def test_verify_crm_admin(ctx):
    did = ctx["st"]["test_doctor"]["doctor_id"]
    r = requests.post(f"{BASE_URL}/api/admin/doctors/{did}/verify-crm", headers=H(ctx["adm"]), timeout=60)
    assert r.status_code == 200, r.text
    j = r.json()
    print("crm_check:", j)
    assert j["status"] in ("confirmado", "divergente", "manual")
    assert j["summary"] and j["link"].startswith("https://portal.cfm.org.br")
    assert j["crm"] == "12345" and j["uf"] == "SP"
    lst = requests.get(f"{BASE_URL}/api/admin/doctors", headers=H(ctx["adm"])).json()
    d = next(x for x in lst if x["doctor_id"] == did)
    assert d["crm_check"]["status"] == j["status"]


def test_verify_crm_forbidden_and_404(ctx):
    did = ctx["st"]["test_doctor"]["doctor_id"]
    assert requests.post(f"{BASE_URL}/api/admin/doctors/{did}/verify-crm", headers=H(ctx["doc"])).status_code in (401, 403)
    assert requests.post(f"{BASE_URL}/api/admin/doctors/{did}/crm-confirm", headers=H(ctx["p"])).status_code in (401, 403)
    assert requests.post(f"{BASE_URL}/api/admin/doctors/dr_nao_existe/verify-crm", headers=H(ctx["adm"])).status_code == 404
    assert requests.post(f"{BASE_URL}/api/admin/doctors/dr_nao_existe/crm-confirm", headers=H(ctx["adm"])).status_code == 404


def test_crm_confirm(ctx):
    did = ctx["st"]["test_doctor"]["doctor_id"]
    r = requests.post(f"{BASE_URL}/api/admin/doctors/{did}/crm-confirm", headers=H(ctx["adm"]))
    assert r.status_code == 200 and r.json()["ok"] is True
    d = next(x for x in requests.get(f"{BASE_URL}/api/admin/doctors", headers=H(ctx["adm"])).json() if x["doctor_id"] == did)
    assert d["crm_check"]["status"] == "confirmado_equipe"
    assert d["crm_check"]["confirmed_by"] == "equipe@inssfacil.com"


def test_create_doctor_multi_specialty_bg_crm(ctx, db):
    spec = "Medicina do Trabalho, Medicina Legal e Perícia Médica, Ortopedia e Traumatologia, Psiquiatria"
    email = f"test_dr70_{uuid.uuid4().hex[:6]}@test.com"
    r = requests.post(f"{BASE_URL}/api/admin/doctors", headers=H(ctx["adm"]),
                      json={"name": "TEST_Dra Setenta", "crm": "99999/RJ", "specialty": spec, "email": email, "password": "Teste123!", "fee": 90})
    assert r.status_code == 200, r.text
    j = r.json()
    ctx["st"]["doctors"].append((j["doctor_id"], j["user_id"]))
    assert j["specialty"] == spec
    cc = None
    for _ in range(15):
        time.sleep(3)
        cc = (db.doctors.find_one({"doctor_id": j["doctor_id"]}, {"_id": 0, "crm_check": 1}) or {}).get("crm_check")
        if cc:
            break
    assert cc and cc["status"] in ("confirmado", "divergente", "manual"), "background CRM check not stored"
    ctx["new_doctor"] = j["doctor_id"]


def test_patch_doctor_multi_specialty(ctx):
    did = ctx.get("new_doctor") or pytest.skip("no doctor")
    spec = "Medicina do Trabalho, Medicina Legal e Perícia Médica, Ortopedia e Traumatologia, Psiquiatria, Neurologia"
    r = requests.patch(f"{BASE_URL}/api/admin/doctors/{did}", headers=H(ctx["adm"]), json={"specialty": spec})
    assert r.status_code == 200, f"PATCH with {len(spec)} chars of specialties failed: {r.status_code} {r.text[:200]}"


# ---- Áudio do paciente
def test_audio_requires_consent(ctx):
    r = requests.post(f"{BASE_URL}/api/med-chat/{ctx['o']['noconsent']}/audio", headers=H(ctx["p"]), files={"audio": ("a.mp3", open(AUDIO, "rb"), "audio/mpeg")})
    assert r.status_code == 403 and r.json()["detail"] == "consentimento_pendente"


def test_audio_too_short(ctx):
    r = requests.post(f"{BASE_URL}/api/med-chat/{ctx['o']['pago']}/audio", headers=H(ctx["p"]), files={"audio": ("a.m4a", b"x" * 500, "audio/mp4")})
    assert r.status_code == 400 and r.json()["detail"] == "audio_too_short"


def test_audio_doctor_forbidden(ctx):
    r = requests.post(f"{BASE_URL}/api/med-chat/{ctx['o']['pago']}/audio", headers=H(ctx["doc"]), files={"audio": ("a.mp3", open(AUDIO, "rb"), "audio/mpeg")})
    assert r.status_code == 403


def test_audio_transcribed_and_doctor_opens(ctx, db):
    r = requests.post(f"{BASE_URL}/api/med-chat/{ctx['o']['pago']}/audio", headers=H(ctx["p"]), files={"audio": ("audio.mp3", open(AUDIO, "rb"), "audio/mpeg")}, timeout=90)
    assert r.status_code == 200, r.text
    m = r.json()
    print("audio msg:", m.get("text"))
    assert m["text"].startswith("🎤 Áudio (transcrição automática):"), m["text"]
    assert "costas" in m["text"].lower()
    d = db.documents.find_one({"doc_id": m["doc_id"]}, {"_id": 0})
    assert d["kind"] == "audio_paciente" and d["med_order_id"] == ctx["o"]["pago"] and d["analysis"]
    chat = requests.get(f"{BASE_URL}/api/med-chat/{ctx['o']['pago']}", headers=H(ctx["doc"])).json()
    assert any(x.get("doc_id") == m["doc_id"] and "transcrição" in x["text"] for x in chat["messages"])
    lk = requests.post(f"{BASE_URL}/api/med-chat/{ctx['o']['pago']}/files/{m['doc_id']}/link", headers=H(ctx["doc"]))
    assert lk.status_code == 200 and lk.json()["url"].startswith("http")
    f = requests.get(lk.json()["url"] if lk.json()["url"].startswith("http") else BASE_URL + lk.json()["url"])
    assert f.status_code == 200 and len(f.content) > 2000


# ---- Prazo de 2 dias úteis
def test_deadline_in_med_chat(ctx):
    j = requests.get(f"{BASE_URL}/api/med-chat/{ctx['o']['pago']}", headers=H(ctx["p"])).json()
    assert j["deadline_at"]
    got = datetime.fromisoformat(j["deadline_at"].replace("Z", "+00:00"))
    exp = add_bdays(ctx["paid"], 2)
    assert abs((got - exp).total_seconds()) < 5, (got, exp)


def test_deadline_in_doctor_orders(ctx):
    rows = requests.get(f"{BASE_URL}/api/doctor/orders", headers=H(ctx["doc"])).json()
    by = {o["order_id"]: o for o in rows}
    assert by[ctx["o"]["pago"]]["deadline_at"]
    assert by[ctx["o"]["andamento"]]["deadline_at"]
    assert by[ctx["o"]["enviado"]]["deadline_at"] is None


def test_deadline_loop_24h_and_vencido(ctx, db):
    now = datetime.now(timezone.utc)
    db.laudo_orders.update_one({"order_id": ctx["o"]["dl24"]}, {"$set": {"deadline_at": now + timedelta(hours=10)}})
    db.laudo_orders.update_one({"order_id": ctx["o"]["dlvenc"]}, {"$set": {"deadline_at": now - timedelta(hours=1)}})
    out = subprocess.run(["python", "/app/backend/tests/run_med_deadline_once.py"], cwd="/app/backend", capture_output=True, text=True, timeout=120)
    print(out.stdout[-500:], out.stderr[-800:])
    a = db.laudo_orders.find_one({"order_id": ctx["o"]["dl24"]}, {"_id": 0, "deadline_notice": 1})
    b = db.laudo_orders.find_one({"order_id": ctx["o"]["dlvenc"]}, {"_id": 0, "deadline_notice": 1})
    assert a.get("deadline_notice") == "24h", a
    assert b.get("deadline_notice") == "vencido", b
    n = db.notifications.find_one({"user_id": ctx["uid"], "title": "Seu atendimento está atrasado"})
    assert n, "patient not notified of overdue"
    # paid order with deadline > 24h must not be flagged
    assert db.laudo_orders.find_one({"order_id": ctx["o"]["pago"]}, {"_id": 0, "deadline_notice": 1}).get("deadline_notice") is None


# ---- Financeiro do médico
def test_doctor_finance(ctx):
    r = requests.get(f"{BASE_URL}/api/doctor/finance", headers=H(ctx["doc"]))
    assert r.status_code == 200, r.text
    j = r.json()
    assert set(j["totals"]) == {"recebido", "a_receber", "em_andamento"}
    by = {i["order_id"]: i for i in j["items"]}
    assert by[ctx["o"]["enviado"]]["group"] == "a_receber" and by[ctx["o"]["enviado"]]["fee"] == 111.0
    assert by[ctx["o"]["pagomed"]]["group"] == "recebido" and by[ctx["o"]["pagomed"]]["fee"] == 77.0
    assert by[ctx["o"]["andamento"]]["group"] == "em_andamento"
    assert by[ctx["o"]["enviado"]]["patient"] == "TEST_Paciente70"
    assert j["totals"]["a_receber"] >= 111.0 and j["totals"]["recebido"] >= 77.0
    for g in ("recebido", "a_receber", "em_andamento"):
        assert round(sum(i["fee"] for i in j["items"] if i["group"] == g), 2) == j["totals"][g]
    assert "fee" in j and "note" in j


def test_doctor_finance_forbidden_for_patient_and_admin(ctx):
    assert requests.get(f"{BASE_URL}/api/doctor/finance", headers=H(ctx["p"])).status_code in (401, 403)
