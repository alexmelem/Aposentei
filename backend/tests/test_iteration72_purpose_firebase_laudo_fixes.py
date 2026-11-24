# Iter 72: ciência de finalidade (consentimento do chat), Firebase Analytics nas páginas web, correções iter 71 do laudo
# NUNCA envia um laudo válido (criaria documento real no Autentique): todos os POST /laudo aqui devem ser recusados antes.
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from pymongo import MongoClient

BASE_URL = ""
for line in open("/app/frontend/.env"):
    if line.startswith("EXPO_PUBLIC_BACKEND_URL="):
        BASE_URL = line.split("=", 1)[1].strip().strip('"').rstrip("/")


def _env(key):
    for line in open("/app/backend/.env"):
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')


def H(t):
    return {"Authorization": f"Bearer {t}"}


def _login(email, pw):
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {email}")
    return r.json()["session_token"]


LONG_TEXT = ("Paciente com lombalgia crônica há 5 anos, com irradiação para membro inferior esquerdo, "
             "ressonância mostra hérnia discal L4-L5. Limitação para carregar peso e ficar em pé por longos períodos.")
FINAL = "Incapacidade parcial e permanente para a atividade habitual de pedreiro."


@pytest.fixture(scope="module")
def ctx():
    c = MongoClient(_env("MONGO_URL"))
    db = c[_env("DB_NAME")]
    t = uuid.uuid4().hex[:6]
    now = datetime.now(timezone.utc)
    em = f"test_it72_{t}@example.com"
    r = requests.post(f"{BASE_URL}/api/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "TEST_IT72 Paciente", "phone": "11987654321"}, timeout=30)
    assert r.status_code == 200, r.text
    uid, ptok = r.json()["user"]["user_id"], r.json()["session_token"]
    db.users.update_one({"user_id": uid}, {"$set": {"private_app_ack_at": now, "terms_ack_at": now, "terms_ack_version": "2026-06"}})
    doc = db.users.find_one({"email": "medico@aposentei.com"}, {"_id": 0, "doctor_id": 1})
    o1, o2 = f"ld_test72{t}a", f"ld_test72{t}b"
    base = {"user_id": uid, "client_name": "TEST_IT72 Paciente", "doctor_id": doc["doctor_id"], "doctor_name": "Dr. Teste Médico", "price": 150, "created_at": now}
    db.laudo_orders.insert_one({**base, "order_id": o1, "status": "pago", "paid_at": now - timedelta(minutes=5)})
    db.laudo_orders.insert_one({**base, "order_id": o2, "user_id": "TEST_it72_other", "status": "laudo_assinando", "paid_at": now - timedelta(days=1),
                                "laudo_text": LONG_TEXT, "laudo_final_text": FINAL, "laudo_correlation": "TEST correlação salva", "laudo_conclusion": "favoravel",
                                "laudo_ai_used": True, "laudo_sent_at": now})
    dtok = _login("medico@aposentei.com", "Medico2026")
    yield {"db": db, "uid": uid, "ptok": ptok, "dtok": dtok, "o1": o1, "o2": o2}
    db.med_messages.delete_many({"order_id": {"$in": [o1, o2]}})
    db.laudo_orders.delete_many({"order_id": {"$in": [o1, o2]}})
    db.notifications.delete_many({"user_id": uid})
    db.user_sessions.delete_many({"user_id": uid})
    db.users.delete_one({"user_id": uid})
    c.close()


# Firebase Analytics: script + tag em todas as páginas
class TestFirebase:
    def test_firebase_js(self):
        r = requests.get(f"{BASE_URL}/api/firebase.js", timeout=30)
        assert r.status_code == 200
        assert "javascript" in r.headers.get("content-type", "")
        assert "Firebase" in r.text or "initializeApp" in r.text

    @pytest.mark.parametrize("path", ["/api/web/", "/api/conheca", "/api/termos", "/api/privacidade", "/api/isencao"])
    def test_pages_have_tag(self, path):
        r = requests.get(f"{BASE_URL}{path}", timeout=30)
        assert r.status_code == 200, f"{path} -> {r.status_code}"
        assert '<script type="module" src="/api/firebase.js"></script>' in r.text, f"tag ausente em {path}"


# Consentimento com ciência de finalidade
class TestConsentPurpose:
    def test_consent_text_has_item6(self, ctx):
        r = requests.get(f"{BASE_URL}/api/med-chat/{ctx['o1']}", headers=H(ctx["ptok"]), timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["consent_required"] is True
        assert "6) Estou ciente" in d["consent_text"] and "finalidade exclusiva" in d["consent_text"]
        assert "receitas" in d["consent_text"]

    def test_consent_without_purpose(self, ctx):
        for body in (None, {}, {"purpose_ack": False}):
            r = requests.post(f"{BASE_URL}/api/med-chat/{ctx['o1']}/consent", headers=H(ctx["ptok"]), json=body, timeout=30)
            assert r.status_code == 400, f"{body} -> {r.status_code} {r.text}"
            assert "ciencia_finalidade_pendente" in r.text
        o = ctx["db"].laudo_orders.find_one({"order_id": ctx["o1"]})
        assert not o.get("patient_consent_at")

    def test_doctor_cannot_consent(self, ctx):
        r = requests.post(f"{BASE_URL}/api/med-chat/{ctx['o1']}/consent", headers=H(ctx["dtok"]), json={"purpose_ack": True}, timeout=30)
        assert r.status_code == 403

    def test_consent_with_purpose(self, ctx):
        r = requests.post(f"{BASE_URL}/api/med-chat/{ctx['o1']}/consent", headers=H(ctx["ptok"]), json={"purpose_ack": True}, timeout=30)
        assert r.status_code == 200 and r.json().get("ok") is True
        o = ctx["db"].laudo_orders.find_one({"order_id": ctx["o1"]})
        assert o.get("patient_consent_at") and o.get("purpose_ack_at")
        assert "finalidade exclusiva" in o.get("patient_consent_text", "")
        g = requests.get(f"{BASE_URL}/api/med-chat/{ctx['o1']}", headers=H(ctx["ptok"]), timeout=30).json()
        assert g["consent_required"] is False and g["can_send"] is True


# Correções iter 71: placeholders, considerações curtas, reabertura
class TestLaudoFixes:
    @pytest.mark.parametrize("ph", ["[COMPLETAR: data do exame]", "[completar]", "[ COMPLETAR, se houver]", "[Completar - CID]"])
    @pytest.mark.parametrize("field", ["text", "final_text", "correlation"])
    def test_placeholder_variants_rejected(self, ctx, ph, field):
        body = {"text": LONG_TEXT, "conclusion": "favoravel", "final_text": FINAL, "correlation": "", "ai_used": False, "agreed": True}
        body[field] = body[field] + " " + ph
        r = requests.post(f"{BASE_URL}/api/doctor/med/{ctx['o1']}/laudo", headers=H(ctx["dtok"]), json=body, timeout=30)
        assert r.status_code == 400 and "laudo_incompleto" in r.text, f"{field}/{ph} -> {r.status_code} {r.text[:200]}"

    def test_draft_short_considerations(self, ctx):
        for body in ({"considerations": "curto demais"}, {"considerations": " " * 50 + "abc"}, {}):
            r = requests.post(f"{BASE_URL}/api/doctor/med/{ctx['o1']}/laudo-draft", headers=H(ctx["dtok"]), json=body, timeout=60)
            assert r.status_code == 400 and "consideracoes_curtas" in r.text, f"{body} -> {r.status_code} {r.text[:200]}"

    def test_draft_patient_forbidden(self, ctx):
        r = requests.post(f"{BASE_URL}/api/doctor/med/{ctx['o1']}/laudo-draft", headers=H(ctx["ptok"]), json={"considerations": LONG_TEXT}, timeout=30)
        assert r.status_code == 403

    def test_reopen_laudo_assinando_returns_fields(self, ctx):
        r = requests.get(f"{BASE_URL}/api/med-chat/{ctx['o2']}", headers=H(ctx["dtok"]), timeout=30)
        assert r.status_code == 200, r.text
        o = r.json()["order"]
        assert o["status"] == "laudo_assinando"
        assert o["laudo_text"] == LONG_TEXT and o["laudo_final_text"] == FINAL
        assert o["laudo_correlation"] == "TEST correlação salva" and o["laudo_conclusion"] == "favoravel"

    def test_reopen_returns_ai_used(self, ctx):
        # sem laudo_ai_used no GET, reenviar o laudo reaberto perde a menção "elaborada com apoio de IA"
        o = requests.get(f"{BASE_URL}/api/med-chat/{ctx['o2']}", headers=H(ctx["dtok"]), timeout=30).json()["order"]
        assert "laudo_ai_used" in o, "laudo_ai_used não volta no GET do médico"
