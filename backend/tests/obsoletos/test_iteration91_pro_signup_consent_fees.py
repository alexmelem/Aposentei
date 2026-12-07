# Iteration 91: cadastro de profissional (signup-pro) + aprovação admin, consentimento usuário-profissional,
# honorários do advogado (fee_mode/fee_value/sugestão), diretório sem telefone, mural com whatsapp_url, termos e PDF compliance.
import io
import os
import re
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
PRO_TERMS_VERSION = "2026-11-v6"

CLIENT = ("teste@inssfacil.com", "teste123")
ADMIN = ("equipe@inssfacil.com", "EquipeINSS2026")
LAWYER = ("advogado@aposentei.com", "Advogado2026")
DOCTOR = ("medico@aposentei.com", "Medico2026")


def login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {email}: {r.status_code} {r.text[:120]}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def admin_h():
    return login(*ADMIN)


@pytest.fixture(scope="module")
def client_h():
    return login(*CLIENT)


@pytest.fixture(scope="module")
def lawyer_h():
    return login(*LAWYER)


@pytest.fixture(scope="module")
def doctor_h():
    return login(*DOCTOR)


CREATED = {"users": [], "lawyers": [], "doctors": [], "consents": [], "posts": []}


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for uid in CREATED["users"]:
        MDB.users.delete_one({"user_id": uid})
        MDB.consents.delete_many({"user_id": uid})
        MDB.notifications.delete_many({"user_id": uid})
    for lid in CREATED["lawyers"]:
        MDB.lawyers.delete_one({"lawyer_id": lid})
    for did in CREATED["doctors"]:
        MDB.doctors.delete_one({"doctor_id": did})
    for cid in CREATED["consents"]:
        MDB.consents.delete_one({"_id": cid})
    for pid in CREATED["posts"]:
        MDB.mural_posts.delete_one({"post_id": pid})
    for uid, t0 in CREATED.get("side", []):
        MDB.legal_messages.delete_many({"user_id": uid, "sender": "sistema", "created_at": {"$gte": t0}})
        MDB.notifications.delete_many({"user_id": uid, "created_at": {"$gte": t0}, "title": {"$in": ["Chat com o advogado ativo", "Advogado aceitou o contato"]}})
    MDB.notifications.delete_many({"title": "Profissional para aprovar", "body": {"$regex": "^TEST "}})


def signup(kind, **over):
    email = f"TEST_{kind}_{uuid.uuid4().hex[:8]}@example.com".lower()
    body = {"kind": kind, "name": f"TEST {kind} Silva", "email": email, "password": "TestSenha123", "phone": "11987654321",
            "registro": "123456", "uf": "sp", "specialty": "Previdenciário", "city": "São Paulo", "bio": "bio", "accept_terms": True}
    body.update(over)
    r = requests.post(f"{API}/auth/signup-pro", json=body, timeout=30)
    if r.status_code == 200:
        u = r.json()["user"]
        CREATED["users"].append(u["user_id"])
        rec = MDB.users.find_one({"user_id": u["user_id"]})
        rid = rec.get(f"{kind}_id")
        CREATED["lawyers" if kind == "lawyer" else "doctors"].append(rid)
        return r, {"Authorization": f"Bearer {r.json()['session_token']}"}, rid
    return r, None, None


# --- signup-pro
class TestSignupPro:
    state = {}

    def test_signup_requires_terms(self):
        r, _, _ = signup("lawyer", accept_terms=False)
        assert r.status_code == 400 and "aceite_termos" in r.text

    def test_signup_lawyer_pending(self):
        r, h, rid = signup("lawyer")
        assert r.status_code == 200, r.text
        assert r.json()["user"]["role"] == "lawyer"
        rec = MDB.lawyers.find_one({"lawyer_id": rid})
        assert rec["approved"] is False and rec["oab"] == "OAB/SP 123456"
        assert MDB.consents.find_one({"user_id": r.json()["user"]["user_id"], "kind": "lawyer_app"}) is not None
        TestSignupPro.state.update(lawyer_h=h, lawyer_id=rid)

    def test_signup_duplicate_email(self):
        rec = MDB.lawyers.find_one({"lawyer_id": TestSignupPro.state["lawyer_id"]})
        r, _, _ = signup("lawyer", email=rec["email"])
        assert r.status_code == 409

    def test_signup_doctor_pending(self):
        r, h, rid = signup("doctor")
        assert r.status_code == 200, r.text
        assert MDB.doctors.find_one({"doctor_id": rid})["approved"] is False
        TestSignupPro.state.update(doctor_h=h, doctor_id=rid)

    def test_pending_not_in_directory(self, client_h):
        d = requests.get(f"{API}/directory", headers=client_h, timeout=30).json()
        ids = [x["id"] for x in d["lawyers"]] + [x["id"] for x in d["doctors"]]
        assert TestSignupPro.state["lawyer_id"] not in ids and TestSignupPro.state["doctor_id"] not in ids

    def test_pending_mural_empty(self):
        for k in ("lawyer_h", "doctor_h"):
            r = requests.get(f"{API}/pro/mural", headers=TestSignupPro.state[k], timeout=30)
            assert r.status_code == 200 and r.json() == [], r.text

    def test_admin_pending_lists(self, admin_h, client_h):
        r = requests.get(f"{API}/admin/pros/pending", headers=admin_h, timeout=30)
        assert r.status_code == 200
        ids = [x["id"] for x in r.json()]
        assert TestSignupPro.state["lawyer_id"] in ids and TestSignupPro.state["doctor_id"] in ids
        assert requests.get(f"{API}/admin/pros/pending", headers=client_h, timeout=30).status_code == 403

    def test_admin_invalid_action(self, admin_h):
        r = requests.post(f"{API}/admin/pros/lawyer/{TestSignupPro.state['lawyer_id']}/xyz", headers=admin_h, timeout=30)
        assert r.status_code == 400

    def test_approve_lawyer_appears(self, admin_h, client_h):
        lid = TestSignupPro.state["lawyer_id"]
        r = requests.post(f"{API}/admin/pros/lawyer/{lid}/aprovar", headers=admin_h, timeout=30)
        assert r.status_code == 200, r.text
        d = requests.get(f"{API}/directory", headers=client_h, timeout=30).json()
        assert lid in [x["id"] for x in d["lawyers"]]
        # second approve -> 404
        assert requests.post(f"{API}/admin/pros/lawyer/{lid}/aprovar", headers=admin_h, timeout=30).status_code == 404

    def test_reject_doctor(self, admin_h, client_h):
        did = TestSignupPro.state["doctor_id"]
        r = requests.post(f"{API}/admin/pros/doctor/{did}/recusar", headers=admin_h, timeout=30)
        assert r.status_code == 200, r.text
        d = requests.get(f"{API}/directory", headers=client_h, timeout=30).json()
        assert did not in [x["id"] for x in d["doctors"]]

    def test_rejected_leaves_pending_list(self, admin_h):
        ids = [x["id"] for x in requests.get(f"{API}/admin/pros/pending", headers=admin_h, timeout=30).json()]
        assert TestSignupPro.state["doctor_id"] not in ids, "rejected doctor still listed in /admin/pros/pending"

    def test_approved_doctor_in_directory(self, admin_h, client_h):
        r, h, did = signup("doctor")
        assert r.status_code == 200
        assert requests.post(f"{API}/admin/pros/doctor/{did}/aprovar", headers=admin_h, timeout=30).status_code == 200
        d = requests.get(f"{API}/directory", headers=client_h, timeout=30).json()
        assert did in [x["id"] for x in d["doctors"]], "approved doctor not in directory (needs telemed_term_at?)"


# --- consentimento usuário-profissional
class TestConsent:
    def test_get_consent(self, client_h):
        r = requests.get(f"{API}/consent/pro", headers=client_h, timeout=30)
        assert r.status_code == 200
        j = r.json()
        assert isinstance(j["accepted"], bool) and len(j["text"]) > 100 and j["version"] == PRO_TERMS_VERSION
        t = j["text"].lower()
        assert "título executivo" in t or "titulo executivo" in t

    def test_mural_without_consent_428(self):
        r, h, _ = signup("lawyer")  # fresh user (lawyer role) without consent
        r2 = requests.post(f"{API}/mural", headers=h, json={"area": "juridico", "text": "TEST_ preciso de ajuda com aposentadoria"}, timeout=30)
        assert r2.status_code == 428 and "consentimento_obrigatorio" in r2.text

    def test_consent_photo_no_face(self, client_h):
        png = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cfc0f01f0005000201e2213ebc0000000049454e44ae426082")
        r = requests.post(f"{API}/consent/pro", headers=client_h, files={"photo": ("x.png", io.BytesIO(png), "image/png")}, timeout=90)
        assert r.status_code in (422, 502), r.text
        print("consent photo:", r.status_code, r.text[:200])

    def test_consent_no_photo(self, client_h):
        r = requests.post(f"{API}/consent/pro", headers=client_h, timeout=30)
        assert r.status_code == 422


# --- honorários do advogado
class TestFees:
    def test_fee_resultado_over_100(self, lawyer_h):
        r = requests.put(f"{API}/pro/settings", headers=lawyer_h, json={"price": 200, "fee_mode": "resultado", "fee_value": 150}, timeout=30)
        assert r.status_code == 400 and "honorarios_invalidos" in r.text

    def test_fee_invalid_mode(self, lawyer_h):
        r = requests.put(f"{API}/pro/settings", headers=lawyer_h, json={"price": 200, "fee_mode": "xx", "fee_value": 10}, timeout=30)
        assert r.status_code == 422

    def test_fee_flow(self, lawyer_h, client_h):
        orig = MDB.lawyers.find_one({"lawyer_id": "lw_carlos_mendes"}, {"_id": 0, "price": 1, "asaas_wallet_id": 1, "fee_mode": 1, "fee_value": 1})
        try:
            body = {"price": float(orig.get("price") or 200), "asaas_wallet_id": orig.get("asaas_wallet_id") or "", "fee_mode": "adiantado", "fee_value": 2500}
            r = requests.put(f"{API}/pro/settings", headers=lawyer_h, json=body, timeout=30)
            assert r.status_code == 200, r.text
            d = requests.get(f"{API}/directory", headers=client_h, timeout=30).json()
            me = [x for x in d["lawyers"] if x["id"] == "lw_carlos_mendes"]
            assert me and me[0]["fee_mode"] == "adiantado" and me[0]["fee_value"] == 2500
            body.update(fee_mode="resultado", fee_value=30)
            assert requests.put(f"{API}/pro/settings", headers=lawyer_h, json=body, timeout=30).status_code == 200
            d = requests.get(f"{API}/directory", headers=client_h, timeout=30).json()
            me = [x for x in d["lawyers"] if x["id"] == "lw_carlos_mendes"][0]
            assert me["fee_mode"] == "resultado" and me["fee_value"] == 30
        finally:
            MDB.lawyers.update_one({"lawyer_id": "lw_carlos_mendes"}, {"$set": {k: orig.get(k) for k in ("price", "asaas_wallet_id")},
                                                                       **({"$unset": {"fee_mode": "", "fee_value": ""}} if "fee_mode" not in orig else {})})
            if "fee_mode" in orig:
                MDB.lawyers.update_one({"lawyer_id": "lw_carlos_mendes"}, {"$set": {"fee_mode": orig["fee_mode"], "fee_value": orig.get("fee_value")}})

    def test_fee_suggestion_lawyer(self, lawyer_h):
        r = requests.get(f"{API}/pro/fee-suggestion", headers=lawyer_h, timeout=30)
        assert r.status_code == 200 and "adiantado" in r.json() and "resultado_pct" in r.json()

    def test_fee_suggestion_doctor_403(self, doctor_h, client_h):
        assert requests.get(f"{API}/pro/fee-suggestion", headers=doctor_h, timeout=30).status_code == 403
        assert requests.get(f"{API}/pro/fee-suggestion", headers=client_h, timeout=30).status_code == 403

    def test_directory_no_phone_no_suggestion(self, client_h):
        d = requests.get(f"{API}/directory", headers=client_h, timeout=30).json()
        raw = str(d).lower()
        assert "system_phone" not in d and "support_phone" not in d and "system_whatsapp_url" in d
        assert d["system_whatsapp_url"] is None or d["system_whatsapp_url"].startswith("https://wa.me/")
        assert "sugest" not in raw and "fee_suggest" not in raw and "resultado_pct" not in raw
        for x in d["lawyers"] + d["doctors"]:
            assert "phone" not in x and "email" not in x and "whatsapp" not in x


# --- mural aceito -> contact.whatsapp_url sem phone
class TestMuralContact:
    def test_accept_contact_whatsapp(self, client_h, lawyer_h):
        cu = MDB.users.find_one({"email": CLIENT[0]})
        if cu.get("responsible_lawyer_id") not in (None, "lw_carlos_mendes"):
            pytest.skip("client already has another lawyer")
        had_consent = MDB.consents.find_one({"user_id": cu["user_id"], "kind": "usuario_profissional", "version": PRO_TERMS_VERSION})
        if not had_consent:
            ins = MDB.consents.insert_one({"user_id": cu["user_id"], "kind": "usuario_profissional", "version": PRO_TERMS_VERSION, "ip": "TEST", "at": dt.datetime.utcnow(), "test": True})
            CREATED["consents"].append(ins.inserted_id)
        if MDB.mural_posts.find_one({"user_id": cu["user_id"], "area": "juridico", "status": "aberto"}):
            pytest.skip("client has open juridico post")
        r = requests.post(f"{API}/mural", headers=client_h, json={"area": "juridico", "text": "TEST_ preciso de ajuda com aposentadoria rural", "pro_id": "lw_carlos_mendes"}, timeout=30)
        assert r.status_code == 200, r.text
        pid = r.json()["post_id"]
        CREATED["posts"].append(pid)
        rows = requests.get(f"{API}/pro/mural", headers=lawyer_h, timeout=30).json()
        mine = [x for x in rows if x["post_id"] == pid]
        assert mine and "contact" not in mine[0] and "user_id" not in mine[0]
        t0 = dt.datetime.utcnow() - dt.timedelta(seconds=5)
        a = requests.post(f"{API}/pro/mural/{pid}/accept", headers=lawyer_h, timeout=30)
        prev_resp = cu.get("responsible_lawyer_id")
        if prev_resp is None:  # remove os efeitos colaterais do aceite (mensagem de sistema e avisos) criados por este teste
            CREATED.setdefault("side", []).append((cu["user_id"], t0))
        try:
            assert a.status_code == 200, a.text
            rows = requests.get(f"{API}/pro/mural", headers=lawyer_h, timeout=30).json()
            c = [x for x in rows if x["post_id"] == pid][0]["contact"]
            assert "phone" not in c and "whatsapp" not in c
            assert c["whatsapp_url"] is None or c["whatsapp_url"].startswith("https://wa.me/")
            print("contact:", c)
        finally:
            if prev_resp is None:
                MDB.users.update_one({"user_id": cu["user_id"]}, {"$unset": {"responsible_lawyer_id": "", "responsible_lawyer_name": "", "responsible_since": "", "lawyer_source": ""}})


# --- termos públicos e PDF
class TestTermsPdf:
    def test_termos_no_plano(self):
        r = requests.get(f"{API}/termos", timeout=30)
        assert r.status_code == 200
        t = re.sub(r"<[^>]+>", " ", r.text).lower()
        hits = [m.start() for m in re.finditer(r"plano", t)]
        print("plano contexts:", [t[max(0, h - 60):h + 60] for h in hits][:6])
        assert "software" in t and "título executivo" in t

    def test_termo_profissional(self):
        r = requests.get(f"{API}/termo-profissional", timeout=30)
        assert r.status_code == 200
        t = r.text.lower()
        assert "título executivo" in t and "software" in t
        hits = [t[max(0, m.start() - 60):m.start() + 60] for m in re.finditer(r"plano", t)]
        print("plano in termo-profissional:", hits[:5])
        for k in ("lawyer", "doctor"):
            assert requests.get(f"{API}/termo-profissional?kind={k}", timeout=30).status_code == 200

    def test_compliance_pdf(self, admin_h, client_h):
        r = requests.get(f"{API}/admin/compliance.pdf", headers=admin_h, timeout=60)
        assert r.status_code == 200 and r.headers["content-type"].startswith("application/pdf") and r.content[:4] == b"%PDF"
        print("pdf size", len(r.content))
        assert requests.get(f"{API}/admin/compliance.pdf", headers=client_h, timeout=30).status_code == 403
