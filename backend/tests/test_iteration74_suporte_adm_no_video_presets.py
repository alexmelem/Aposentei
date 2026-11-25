# Iter 74: rename "Apoio do App" -> "Equipe de Suporte Administrativo", consulta médica só texto/áudio, pedidos de exame prontos
import os, uuid
from datetime import datetime, timedelta, timezone
import pytest, requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
BASE = (os.environ.get('EXPO_PUBLIC_BACKEND_URL') or [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0]).rstrip('/')
B = BASE + "/api"
PRESETS = ["Laudo do seu médico (últimos 6 meses)", "Exames de imagem (raio-X, ressonância ou tomografia)", "Exames de sangue recentes",
           "Receitas e remédios que você usa", "Atestados e afastamentos anteriores", "Relatório ou prontuário do hospital", "CAT (acidente de trabalho)", "Foto da parte do corpo afetada"]


def login(email, pw):
    r = requests.post(f"{B}/auth/login", json={"email": email, "password": pw})
    if r.status_code != 200:
        pytest.skip(f"login falhou {email}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def ctx():
    t = uuid.uuid4().hex[:6]
    now = datetime.now(timezone.utc)
    p = requests.post(f"{B}/auth/signup", json={"email": f"test_it74_{t}@example.com", "password": "TEST_pass123", "name": "TEST_IT74 Paciente", "phone": "11987654321"}).json()
    uid = p["user"]["user_id"]
    d1 = db.doctors.find_one({"email": "medico@aposentei.com"}, {"_id": 0})
    oid = f"ld_test74{t}"
    db.laudo_orders.insert_one({"order_id": oid, "user_id": uid, "client_name": "TEST_IT74 Paciente", "doctor_id": d1["doctor_id"], "doctor_name": d1["name"], "price": 150, "doctor_fee": 100,
                                "status": "pago", "created_at": now, "paid_at": now, "patient_consent_at": now})
    yield {"uid": uid, "oid": oid, "doc": login("medico@aposentei.com", "Medico2026"), "pat": {"Authorization": f"Bearer {p['session_token']}"}}
    db.med_messages.delete_many({"order_id": oid}); db.laudo_orders.delete_one({"order_id": oid}); db.audit_log.delete_many({"order_id": oid})
    db.notifications.delete_many({"user_id": uid}); db.users.delete_one({"user_id": uid}); db.user_sessions.delete_many({"user_id": uid})


# Páginas públicas sem "Apoio do App"
@pytest.mark.parametrize("path", ["/conheca", "/termos", "/privacidade"])
def test_public_pages_no_apoio_do_app(path):
    r = requests.get(B + path)
    assert r.status_code == 200
    assert "apoio do app" not in r.text.lower()


@pytest.mark.parametrize("path", ["/conheca", "/termos"])
def test_public_pages_have_new_name(path):
    assert "Suporte Administrativo" in requests.get(B + path).text


def test_privacy_no_video_consulta():
    t = requests.get(B + "/privacidade").text.lower()
    # Consultas médicas não usam videochamada
    assert "videochamada de reuniões e consultas" not in t, "Política de privacidade cita videochamada para consultas"


# Pedidos prontos do médico
def test_preset_exam_requests_all(ctx):
    for txt in PRESETS:
        r = requests.post(f"{B}/doctor/orders/{ctx['oid']}/exam-requests", headers=ctx["doc"], json={"text": txt})
        assert r.status_code == 200, r.text
        assert r.json()["text"] == txt and r.json()["request_id"].startswith("exr_")
    o = db.laudo_orders.find_one({"order_id": ctx["oid"]})
    assert [x["text"] for x in o["exam_requests"]] == PRESETS


def test_preset_appears_in_chat(ctx):
    r = requests.get(f"{B}/med-chat/{ctx['oid']}", headers=ctx["doc"])
    assert r.status_code == 200
    body = str(r.json())
    for txt in PRESETS:
        assert f"Pedido de documento: {txt}" in body


def test_patient_sees_and_is_notified(ctx):
    r = requests.get(f"{B}/med-chat/{ctx['oid']}", headers=ctx["pat"])
    assert r.status_code == 200 and "Exames de sangue recentes" in str(r.json())
    n = db.notifications.count_documents({"user_id": ctx["uid"], "title": "O médico pediu um exame"})
    assert n == len(PRESETS)


def test_free_text_request(ctx):
    r = requests.post(f"{B}/doctor/orders/{ctx['oid']}/exam-requests", headers=ctx["doc"], json={"text": "TEST_Ressonância da coluna lombar"})
    assert r.status_code == 200 and r.json()["text"] == "TEST_Ressonância da coluna lombar"


def test_short_request_rejected(ctx):
    r = requests.post(f"{B}/doctor/orders/{ctx['oid']}/exam-requests", headers=ctx["doc"], json={"text": "ab"})
    assert r.status_code == 422


def test_patient_cannot_request(ctx):
    r = requests.post(f"{B}/doctor/orders/{ctx['oid']}/exam-requests", headers=ctx["pat"], json={"text": "Exames de sangue"})
    assert r.status_code in (401, 403)


def test_doctor_orders_no_meet_needed(ctx):
    r = requests.get(f"{B}/doctor/orders", headers=ctx["doc"])
    assert r.status_code == 200
    o = next((x for x in (r.json() if isinstance(r.json(), list) else r.json().get("orders", [])) if x["order_id"] == ctx["oid"]), None)
    assert o is not None and len(o.get("exam_requests") or []) == len(PRESETS) + 1


# Lembrete do dia anterior: código diz texto e áudio, sem vídeo
def test_reminder_text_source():
    src = open('/app/backend/server.py', encoding='utf-8').read()
    assert "texto e áudio, sem vídeo" in src
    assert "A consulta é só por texto e áudio no app" in src
