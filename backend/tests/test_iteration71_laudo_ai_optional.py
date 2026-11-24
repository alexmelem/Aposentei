# Iter 71: laudo com IA opcional (correlação previdenciária), concordância antes da assinatura + correções iter 70
# (specialty 300, CRM muda -> crm_check refeito, áudio webm transcrito, prazo com horário marcado)
import os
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
TZ = ZoneInfo("America/Sao_Paulo")
WEBM = "/tmp/test_audio.webm"  # gerado a partir de /tmp/test_audio.mp3 com ffmpeg (libopus)


def _env(key):
    for line in open("/app/backend/.env"):
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')


def _login(email, pw):
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw}, timeout=30)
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


def iso(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


@pytest.fixture(scope="module")
def db():
    c = MongoClient(_env("MONGO_URL"))
    yield c[_env("DB_NAME")]
    c.close()


@pytest.fixture(scope="module")
def ctx(db):
    t = uuid.uuid4().hex[:6]
    now = datetime.now(timezone.utc)
    em = f"test_it71_{t}@example.com"
    r = requests.post(f"{BASE_URL}/api/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "TEST_IT71 Paciente", "phone": "11987654321"}, timeout=30)
    assert r.status_code == 200, r.text
    uid, ptok = r.json()["user"]["user_id"], r.json()["session_token"]
    db.users.update_one({"user_id": uid}, {"$set": {"private_app_ack_at": now, "terms_ack_at": now, "terms_ack_version": "2026-06"}})
    doc = db.users.find_one({"email": "medico@aposentei.com"}, {"_id": 0, "doctor_id": 1})
    did = doc["doctor_id"]
    orig_doctor = db.doctors.find_one({"doctor_id": did}, {"_id": 0})
    base = {"user_id": uid, "client_name": "TEST_IT71 Paciente", "doctor_id": did, "doctor_name": orig_doctor.get("name"), "price": 150, "created_at": now}
    o1, o2, o3 = f"ld_testit71{t}a", f"ld_testit71{t}b", f"ld_testit71{t}c"
    db.laudo_orders.insert_one({**base, "order_id": o1, "status": "pago", "paid_at": now - timedelta(minutes=5), "patient_consent_at": now})
    # agendado com horário depois do prazo de 2 dias úteis -> prazo = horário + 1 dia útil
    late = now + timedelta(days=8)
    db.laudo_orders.insert_one({**base, "order_id": o2, "status": "agendado", "paid_at": now, "chat_opened_at": now, "scheduled_at": late})
    # agendado com horário antes do prazo -> prazo = abertura + 2 dias úteis
    soon = now + timedelta(hours=2)
    db.laudo_orders.insert_one({**base, "order_id": o3, "status": "agendado", "paid_at": now, "chat_opened_at": now, "scheduled_at": soon})
    st = {"uid": uid, "ptok": ptok, "did": did, "orig": orig_doctor, "o1": o1, "o2": o2, "o3": o3, "now": now, "late": late, "soon": soon,
          "dtok": _login("medico@aposentei.com", "Medico2026"), "atok": _login("equipe@inssfacil.com", "EquipeINSS2026")}
    yield st
    orders = [o1, o2, o3]
    db.med_messages.delete_many({"order_id": {"$in": orders}})
    db.documents.delete_many({"med_order_id": {"$in": orders}, "user_id": uid})
    db.laudo_orders.delete_many({"order_id": {"$in": orders}})
    db.notifications.delete_many({"user_id": uid})
    db.user_sessions.delete_many({"user_id": uid})
    db.users.delete_one({"user_id": uid})
    # restaura o cadastro do médico de teste (inclusive crm_check)
    time.sleep(3)
    restore = {k: v for k, v in orig_doctor.items()}
    db.doctors.replace_one({"doctor_id": did}, restore)


GOOD_TEXT = "TEST_ Paciente com lombalgia crônica há 3 anos, ressonância com hérnia discal L4-L5, limitação para carregar peso e ficar em pé por longos períodos."
GOOD_FINAL = "TEST_ Incapacidade parcial e permanente para a função habitual."


# --- laudo-draft (IA opcional, só correlação) ---
class TestLaudoDraft:
    def test_draft_returns_only_correlation(self, ctx):
        r = requests.post(f"{BASE_URL}/api/doctor/med/{ctx['o1']}/laudo-draft", headers=H(ctx["dtok"]), json={"considerations": GOOD_TEXT}, timeout=120)
        assert r.status_code == 200, r.text
        txt = r.json()["text"]
        print("DRAFT:", txt[:1200])
        assert len(txt) > 50
        up = txt.upper()
        assert "PARECER FINAL" not in up and "CONCLUSÃO:" not in up and "FAVORÁVEL AO" not in up

    def test_draft_forbidden_for_patient(self, ctx):
        r = requests.post(f"{BASE_URL}/api/doctor/med/{ctx['o1']}/laudo-draft", headers=H(ctx["ptok"]), json={"considerations": GOOD_TEXT}, timeout=30)
        assert r.status_code in (401, 403)


# --- POST laudo: validações (nunca envia um laudo válido) ---
class TestLaudoSignValidation:
    def _post(self, ctx, **kw):
        body = {"text": GOOD_TEXT, "conclusion": "favoravel", "final_text": GOOD_FINAL, "correlation": "", "ai_used": False, "agreed": False}
        body.update(kw)
        return requests.post(f"{BASE_URL}/api/doctor/med/{ctx['o1']}/laudo", headers=H(ctx["dtok"]), json=body, timeout=30)

    def test_without_agreed(self, ctx):
        r = self._post(ctx)
        assert r.status_code == 400 and r.json()["detail"] == "confirmacao_pendente", r.text

    def test_agreed_missing_field_defaults_false(self, ctx):
        body = {"text": GOOD_TEXT, "conclusion": "favoravel", "final_text": GOOD_FINAL}
        r = requests.post(f"{BASE_URL}/api/doctor/med/{ctx['o1']}/laudo", headers=H(ctx["dtok"]), json=body, timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "confirmacao_pendente", r.text

    @pytest.mark.parametrize("field", ["text", "final_text", "correlation"])
    def test_completar_blocks(self, ctx, field):
        val = {"text": GOOD_TEXT, "final_text": GOOD_FINAL, "correlation": "TEST_ corr"}[field] + " [COMPLETAR]"
        r = self._post(ctx, agreed=True, **{field: val})
        assert r.status_code == 400 and r.json()["detail"] == "laudo_incompleto", r.text

    @pytest.mark.parametrize("ph", ["[COMPLETAR: data do exame]", "[COMPLETAR, se houver documentação]", "[completar]"])
    def test_completar_variants_block(self, ctx, ph):
        # a própria IA gera variantes como "[COMPLETAR: ...]"; agreed=False -> se passar do filtro, volta confirmacao_pendente (sem Autentique)
        r = self._post(ctx, agreed=False, correlation=f"TEST_ corr {ph}")
        assert r.status_code == 400 and r.json()["detail"] == "laudo_incompleto", r.text

    def test_short_final_text_422(self, ctx):
        r = self._post(ctx, agreed=True, final_text="curto")
        assert r.status_code == 422, r.text

    def test_missing_final_text_422(self, ctx):
        body = {"text": GOOD_TEXT, "conclusion": "favoravel", "agreed": True}
        r = requests.post(f"{BASE_URL}/api/doctor/med/{ctx['o1']}/laudo", headers=H(ctx["dtok"]), json=body, timeout=30)
        assert r.status_code == 422, r.text

    def test_short_text_422(self, ctx):
        r = self._post(ctx, agreed=True, text="TEST_ curto demais")
        assert r.status_code == 422, r.text

    def test_invalid_conclusion(self, ctx):
        r = self._post(ctx, agreed=True, conclusion="talvez")
        assert r.status_code == 400 and r.json()["detail"] == "conclusao_invalida", r.text

    def test_order_untouched(self, ctx, db):
        o = db.laudo_orders.find_one({"order_id": ctx["o1"]}, {"_id": 0})
        assert o["status"] == "pago" and not o.get("autentique_id")


# --- iter 70: specialty 300 + CRM re-check ---
class TestDoctorPatch:
    def test_specialty_300(self, ctx, db):
        spec = ("TEST_ Ortopedia, Medicina do Trabalho, Psiquiatria, Neurologia, " * 6)[:300]
        r = requests.patch(f"{BASE_URL}/api/admin/doctors/{ctx['did']}", headers=H(ctx["atok"]), json={"specialty": spec}, timeout=30)
        assert r.status_code == 200, r.text
        assert db.doctors.find_one({"doctor_id": ctx["did"]})["specialty"] == spec

    def test_specialty_301_rejected(self, ctx):
        r = requests.patch(f"{BASE_URL}/api/admin/doctors/{ctx['did']}", headers=H(ctx["atok"]), json={"specialty": "x" * 301}, timeout=30)
        assert r.status_code == 422

    def test_crm_change_resets_and_rechecks(self, ctx, db):
        db.doctors.update_one({"doctor_id": ctx["did"]}, {"$set": {"crm_check": {"status": "confirmado_equipe", "crm": "1", "uf": "SP"}}})
        r = requests.patch(f"{BASE_URL}/api/admin/doctors/{ctx['did']}", headers=H(ctx["atok"]), json={"crm": "99887/RJ"}, timeout=30)
        assert r.status_code == 200, r.text
        chk = None
        for _ in range(25):
            time.sleep(1)
            chk = db.doctors.find_one({"doctor_id": ctx["did"]}).get("crm_check")
            if chk and chk.get("crm") == "99887":
                break
        print("CRM_CHECK:", chk)
        assert chk and chk.get("crm") == "99887" and chk.get("uf") == "RJ"
        assert chk["status"] != "confirmado_equipe"
        assert "CFM não liberou" in (chk.get("summary") or "") or chk["status"] in ("confirmado", "divergente")


# --- iter 70: áudio webm transcrito ---
class TestAudioWebm:
    def test_webm_transcribed(self, ctx):
        if not os.path.exists(WEBM):
            pytest.skip("no webm sample")
        with open(WEBM, "rb") as f:
            r = requests.post(f"{BASE_URL}/api/med-chat/{ctx['o1']}/audio", headers=H(ctx["ptok"]), files={"audio": ("audio.webm", f, "audio/webm")}, timeout=120)
        assert r.status_code == 200, r.text
        print("AUDIO MSG:", r.json().get("text"))
        assert "transcrição automática" in r.json()["text"]


# --- iter 70: prazo com horário marcado ---
class TestDeadline:
    def test_late_slot_uses_slot_plus_1bday(self, ctx):
        r = requests.get(f"{BASE_URL}/api/med-chat/{ctx['o2']}", headers=H(ctx["dtok"]), timeout=30)
        assert r.status_code == 200, r.text
        exp = max(add_bdays(ctx["now"], 2), add_bdays(ctx["late"], 1))
        assert abs((iso(r.json()["deadline_at"]) - exp).total_seconds()) < 5, (r.json()["deadline_at"], exp)

    def test_early_slot_uses_open_plus_2bdays(self, ctx):
        r = requests.get(f"{BASE_URL}/api/med-chat/{ctx['o3']}", headers=H(ctx["dtok"]), timeout=30)
        assert r.status_code == 200, r.text
        exp = max(add_bdays(ctx["now"], 2), add_bdays(ctx["soon"], 1))
        assert abs((iso(r.json()["deadline_at"]) - exp).total_seconds()) < 5, (r.json()["deadline_at"], exp)
