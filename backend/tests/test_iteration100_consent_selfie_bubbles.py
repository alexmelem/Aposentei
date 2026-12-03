# Iteration 100: termo profissional sem foto, selfie só p/ procuração/contrato, balões (pros-status), PPP sem advogado, revogação da autorização do Meu INSS
import io
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
import requests
from PIL import Image
from pymongo import MongoClient


def _base():
    url = os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL")
    if not url:
        for line in Path("/app/frontend/.env").read_text().splitlines():
            if line.startswith("EXPO_PUBLIC_BACKEND_URL=") or line.startswith("EXPO_BACKEND_URL="):
                url = line.split("=", 1)[1].strip().strip('"')
                break
    return url.rstrip("/")


def _env(key):
    for line in Path("/app/backend/.env").read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')


BASE = _base()
CLIENT = {"email": "teste@inssfacil.com", "password": "teste123"}
ADMIN = {"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}
LAWYER = {"email": "advogado@aposentei.com", "password": "Advogado2026"}
T0 = datetime.now(timezone.utc)
TAG = uuid.uuid4().hex[:8]
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
FACE = Path(__file__).parent / "assets" / "TEST_face.jpg"
mdb = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]
S = {"procs": [], "ppp": None, "pay": f"pay_TEST_{TAG}"}


def _login(cred):
    r = requests.post(f"{BASE}/api/auth/login", json=cred, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {cred['email']}: {r.status_code}")
    d = r.json()
    return {"Authorization": f"Bearer {d['session_token']}"}, d["user"]["user_id"]


@pytest.fixture(scope="module")
def ctx():
    ch, uid = _login(CLIENT)
    ah, _ = _login(ADMIN)
    lh, _ = _login(LAWYER)
    # TEST_ user (para consentimento e DELETE /gov-credentials sem mexer no login gov.br salvo do cliente teste)
    email = f"test_{TAG}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "TEST_pass123", "name": "TEST Usuario", "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    tu = r.json()
    th = {"Authorization": f"Bearer {tu['session_token']}"}
    tuid = tu["user"]["user_id"]
    yield {"ch": ch, "ah": ah, "lh": lh, "uid": uid, "th": th, "tuid": tuid}
    # cleanup (por id)
    for pid in S["procs"]:
        mdb.procuracoes.delete_one({"proc_id": pid})
    if S["ppp"]:
        mdb.ppp_analyses.delete_one({"ppp_id": S["ppp"]})
    mdb.users.update_one({"user_id": uid}, {"$set": {"responsible_lawyer_id": None}, "$unset": {"lawyer_source": ""}})
    mdb.notifications.delete_many({"user_id": uid, "created_at": {"$gte": T0}, "title": {"$in": ["Documento para assinar", "📄 Parecer do seu PPP liberado"]}})
    for col in mdb.list_collection_names():
        mdb[col].delete_many({"user_id": tuid})


class TestConsentPro:
    def test_consent_false_400(self, ctx):
        r = requests.post(f"{BASE}/api/consent/pro", json={"accepted": False}, headers=ctx["th"], timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "aceite_obrigatorio"

    def test_consent_initially_not_accepted_and_text_no_photo(self, ctx):
        r = requests.get(f"{BASE}/api/consent/pro", headers=ctx["th"], timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["accepted"] is False
        assert "foto de identificação" not in d["text"].lower()

    def test_consent_json_accept(self, ctx):
        r = requests.post(f"{BASE}/api/consent/pro", json={"accepted": True}, headers=ctx["th"], timeout=30)
        assert r.status_code == 200 and r.json() == {"accepted": True}
        g = requests.get(f"{BASE}/api/consent/pro", headers=ctx["th"], timeout=30).json()
        assert g["accepted"] is True
        rec = mdb.consents.find_one({"user_id": ctx["tuid"], "kind": "usuario_profissional"})
        assert rec and rec.get("ip") and rec.get("at")


class TestProsStatus:
    def test_pros_status_new_user(self, ctx):
        r = requests.get(f"{BASE}/api/me/pros-status", headers=ctx["th"], timeout=30)
        assert r.status_code == 200 and r.json() == {"has_lawyer": False, "has_doctor": False}

    def test_pros_status_with_lawyer(self, ctx):
        mdb.users.update_one({"user_id": ctx["tuid"]}, {"$set": {"responsible_lawyer_id": "lw_carlos_mendes", "lawyer_source": "direto"}})
        d = requests.get(f"{BASE}/api/me/pros-status", headers=ctx["th"], timeout=30).json()
        assert d["has_lawyer"] is True and d["has_doctor"] is False
        mdb.users.update_one({"user_id": ctx["tuid"]}, {"$set": {"responsible_lawyer_id": None}, "$unset": {"lawyer_source": ""}})


def _ins_proc(uid, tipo, extra=None):
    pid = f"prc_TEST_{uuid.uuid4().hex[:8]}"
    doc = {"proc_id": pid, "user_id": uid, "lawyer_id": "lw_carlos_mendes", "lawyer_name": "Dr. Carlos Mendes", "path": "TEST/none.pdf",
           "status": "aguardando_assinatura", "created_at": datetime.now(timezone.utc)}
    if tipo:
        doc["tipo"] = tipo
    doc.update(extra or {})
    mdb.procuracoes.insert_one(doc)
    S["procs"].append(pid)
    return pid


class TestSelfieProcuracao:
    def test_selfie_needed_flags(self, ctx):
        ids = {t: _ins_proc(ctx["uid"], t) for t in ("procuracao", "contrato_honorarios", None, "declaracao_residencia")}
        S["ids"] = ids
        rows = {r["proc_id"]: r for r in requests.get(f"{BASE}/api/procuracoes", headers=ctx["ch"], timeout=30).json()}
        assert rows[ids["procuracao"]]["selfie_needed"] is True
        assert rows[ids["contrato_honorarios"]]["selfie_needed"] is True
        assert rows[ids[None]]["selfie_needed"] is True
        assert rows[ids["declaracao_residencia"]]["selfie_needed"] is False
        assert "selfie_path" not in rows[ids["procuracao"]]

    def test_sign_without_selfie_409(self, ctx):
        ids = S["ids"]
        for t in ("procuracao", "contrato_honorarios", None):
            r = requests.post(f"{BASE}/api/procuracoes/{ids[t]}/autentique", headers=ctx["ch"], timeout=30)
            assert r.status_code == 409 and r.json()["detail"] == "selfie_obrigatoria", (t, r.text)
            r = requests.post(f"{BASE}/api/procuracoes/{ids[t]}/assinada", files={"file": ("a.pdf", PDF, "application/pdf")}, headers=ctx["ch"], timeout=30)
            assert r.status_code == 409 and r.json()["detail"] == "selfie_obrigatoria", (t, r.text)

    def test_declaracao_no_selfie_required(self, ctx):
        pid = S["ids"]["declaracao_residencia"]
        r = requests.post(f"{BASE}/api/procuracoes/{pid}/assinada", files={"file": ("a.pdf", PDF, "application/pdf")}, headers=ctx["ch"], timeout=60)
        assert r.status_code != 409, r.text  # vai p/ checagem de assinatura (422), não pede selfie
        # autentique: usa link já existente (não cria documento real no Autentique)
        mdb.procuracoes.update_one({"proc_id": pid}, {"$set": {"autentique_id": "TEST_aut", "autentique_link": "https://example.com/TEST"}})
        r = requests.post(f"{BASE}/api/procuracoes/{pid}/autentique", headers=ctx["ch"], timeout=30)
        assert r.status_code == 200 and r.json()["link"] == "https://example.com/TEST"

    def test_selfie_bad_photo_422(self, ctx):
        buf = io.BytesIO()
        Image.new("RGB", (400, 400), (120, 120, 120)).save(buf, "JPEG")
        r = requests.post(f"{BASE}/api/procuracoes/{S['ids']['procuracao']}/selfie", files={"photo": ("p.jpg", buf.getvalue(), "image/jpeg")}, headers=ctx["ch"], timeout=90)
        assert r.status_code == 422, r.text

    def test_selfie_real_face_ok(self, ctx):
        if not FACE.exists():
            pytest.skip("no face asset")
        pid = S["ids"]["procuracao"]
        r = requests.post(f"{BASE}/api/procuracoes/{pid}/selfie", files={"photo": ("f.jpg", FACE.read_bytes(), "image/jpeg")}, headers=ctx["ch"], timeout=90)
        assert r.status_code == 200 and r.json() == {"ok": True}, r.text
        rows = {x["proc_id"]: x for x in requests.get(f"{BASE}/api/procuracoes", headers=ctx["ch"], timeout=30).json()}
        assert rows[pid].get("selfie_at")
        r = requests.post(f"{BASE}/api/procuracoes/{pid}/assinada", files={"file": ("a.pdf", PDF, "application/pdf")}, headers=ctx["ch"], timeout=60)
        assert r.status_code != 409, r.text  # depois da selfie, segue para a checagem da assinatura


class TestLawyerContrato:
    def test_contrato_honorarios_generation(self, ctx):
        pend = mdb.procuracoes.count_documents({"user_id": ctx["uid"], "tipo": "contrato_honorarios", "status": "aguardando_assinatura", "proc_id": {"$not": {"$regex": "^prc_TEST_"}}})
        assert pend == 0
        mdb.users.update_one({"user_id": ctx["uid"]}, {"$set": {"responsible_lawyer_id": "lw_carlos_mendes", "lawyer_source": "direto"}})
        st = requests.get(f"{BASE}/api/me/pros-status", headers=ctx["ch"], timeout=30).json()
        assert st["has_lawyer"] is True
        r = requests.post(f"{BASE}/api/lawyer/clients/{ctx['uid']}/documentos", json={"tipo": "contrato_honorarios"}, headers=ctx["lh"], timeout=120)
        assert r.status_code == 200, r.text
        pid = r.json()["proc_id"]
        S["procs"].append(pid)
        p = mdb.procuracoes.find_one({"proc_id": pid})
        assert p["tipo_label"] == "Contrato de Prestação de Serviços Advocatícios e Honorários"
        rows = {x["proc_id"]: x for x in requests.get(f"{BASE}/api/procuracoes", headers=ctx["ch"], timeout=30).json()}
        assert rows[pid]["selfie_needed"] is True


class TestPppAndCnis:
    def test_ppp_release_without_lawyer(self, ctx):
        pid = f"ppp_TEST_{TAG}"
        mdb.ppp_analyses.insert_one({"ppp_id": pid, "user_id": ctx["uid"], "status": "pago", "value": 300, "files": [], "doc_ids": [], "created_at": T0, "paid_at": T0})
        S["ppp"] = pid
        r = requests.post(f"{BASE}/api/admin/ppp/{pid}/release", json={"parecer": "TEST_ Parecer de teste do PPP. Ruído acima de 85 dB entre 1996 e 2004 — período pode ser especial."}, headers=ctx["ah"], timeout=60)
        assert r.status_code == 200 and r.json() == {"ok": True}, r.text
        o = mdb.ppp_analyses.find_one({"ppp_id": pid})
        assert o["status"] == "liberado" and not o.get("lawyer_id") and not o.get("lawyer_name")

    def test_cnis_authorization_tz_and_revoke_on_delete(self, ctx):
        mdb.cnis_support.insert_one({"user_id": ctx["tuid"], "asaas_payment_id": S["pay"], "value": 100, "status": "pago", "created_at": datetime.now(timezone.utc), "paid_at": datetime.now(timezone.utc)})
        r = requests.post(f"{BASE}/api/cnis/support/authorize", json={"accepted": True}, headers=ctx["th"], timeout=30)
        assert r.status_code == 200, r.text
        d = requests.get(f"{BASE}/api/cnis/support", headers=ctx["th"], timeout=30).json()
        at = d["support"]["authorization"]["at"]
        assert at.endswith("+00:00"), at
        assert d["auth_text"] is None
        r = requests.delete(f"{BASE}/api/gov-credentials", headers=ctx["th"], timeout=30)
        assert r.status_code == 200
        d = requests.get(f"{BASE}/api/cnis/support", headers=ctx["th"], timeout=30).json()
        assert d["support"]["authorization"] is None and d["auth_text"]
        assert mdb.cnis_support.find_one({"asaas_payment_id": S["pay"]}).get("authorization_revoked_at")
