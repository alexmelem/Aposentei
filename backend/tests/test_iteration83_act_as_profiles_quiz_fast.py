# Iteração 83: escolha de perfil (GET /auth/profiles + header X-Act-As) e questionário com modelo rápido
import time
import pytest, requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
_fe = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0]
B = _fe.rstrip('/') + "/api"

ADMIN = ("equipe@inssfacil.com", "EquipeINSS2026")
DOCTOR = ("medico@aposentei.com", "Medico2026")
LAWYER = ("advogado@aposentei.com", "Advogado2026")
CLIENT = ("teste@inssfacil.com", "teste123")


def _login(cred):
    r = requests.post(f"{B}/auth/login", json={"email": cred[0], "password": cred[1]}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {cred[0]}: {r.status_code} {r.text[:100]}")
    j = r.json(); return j["session_token"]


def H(tok, act=None):
    h = {"Authorization": f"Bearer {tok}"}
    if act is not None:
        h["X-Act-As"] = act
    return h


@pytest.fixture(scope="module")
def tok():
    return {"admin": _login(ADMIN), "doctor": _login(DOCTOR), "lawyer": _login(LAWYER), "client": _login(CLIENT)}


@pytest.fixture(scope="module")
def ids():
    doc = db.doctors.find_one({"user_id": {"$exists": True, "$ne": None}}, {"_id": 0, "doctor_id": 1, "user_id": 1})
    law = db.lawyers.find_one({"lawyer_id": "lw_carlos_mendes"}, {"_id": 0, "lawyer_id": 1, "user_id": 1})
    return {"doctor": doc, "lawyer": law}


# --- GET /auth/profiles
class TestProfiles:
    def test_admin_profiles(self, tok, ids):
        r = requests.get(f"{B}/auth/profiles", headers=H(tok["admin"]), timeout=30)
        assert r.status_code == 200
        p = r.json()["profiles"]
        keys = [x["key"] for x in p]
        assert keys[0] == "" and p[0]["kind"] == "admin"
        assert keys[1] == "user"
        assert f"lawyer:{ids['lawyer']['lawyer_id']}" in keys
        if ids["doctor"]:
            assert f"doctor:{ids['doctor']['doctor_id']}" in keys
        n_doc = db.doctors.count_documents({"user_id": {"$exists": True, "$ne": None}})
        n_law = db.lawyers.count_documents({"user_id": {"$exists": True, "$ne": None}})
        assert len(p) == 2 + n_doc + n_law

    def test_doctor_profiles(self, tok):
        p = requests.get(f"{B}/auth/profiles", headers=H(tok["doctor"]), timeout=30).json()["profiles"]
        assert [(x["key"], x["kind"]) for x in p] == [("", "doctor"), ("user", "user")]

    def test_lawyer_profiles(self, tok):
        p = requests.get(f"{B}/auth/profiles", headers=H(tok["lawyer"]), timeout=30).json()["profiles"]
        assert [(x["key"], x["kind"]) for x in p] == [("", "lawyer"), ("user", "user")]

    def test_client_profiles_empty(self, tok):
        r = requests.get(f"{B}/auth/profiles", headers=H(tok["client"]), timeout=30)
        assert r.status_code == 200 and r.json()["profiles"] == []

    def test_profiles_no_token(self):
        assert requests.get(f"{B}/auth/profiles", timeout=30).status_code == 401


# --- Header X-Act-As
class TestActAs:
    def test_admin_as_user(self, tok):
        me = requests.get(f"{B}/auth/me", headers=H(tok["admin"], "user"), timeout=30).json()
        print("admin as user me:", {k: me.get(k) for k in ("role", "real_role", "acting_as", "phone", "email")})
        assert me["role"] == "user" and me.get("real_role") == "admin"

    def test_admin_as_user_blocked_from_admin(self, tok):
        r = requests.get(f"{B}/admin/users", headers=H(tok["admin"], "user"), timeout=30)
        assert r.status_code in (403, 404)

    def test_admin_as_lawyer(self, tok, ids):
        lid = ids["lawyer"]["lawyer_id"]
        me = requests.get(f"{B}/auth/me", headers=H(tok["admin"], f"lawyer:{lid}"), timeout=30).json()
        assert me["role"] == "lawyer" and me.get("real_role") == "admin"
        assert me["user_id"] == ids["lawyer"]["user_id"]
        r = requests.get(f"{B}/lawyer/clients", headers=H(tok["admin"], f"lawyer:{lid}"), timeout=30)
        assert r.status_code == 200, r.text[:200]

    def test_admin_as_doctor(self, tok, ids):
        if not ids["doctor"]:
            pytest.skip("no doctor with user_id")
        did = ids["doctor"]["doctor_id"]
        me = requests.get(f"{B}/auth/me", headers=H(tok["admin"], f"doctor:{did}"), timeout=30).json()
        assert me["role"] == "doctor" and me.get("real_role") == "admin"
        r = requests.get(f"{B}/doctor/orders", headers=H(tok["admin"], f"doctor:{did}"), timeout=30)
        assert r.status_code == 200, r.text[:200]

    def test_doctor_and_lawyer_as_user(self, tok):
        for k in ("doctor", "lawyer"):
            me = requests.get(f"{B}/auth/me", headers=H(tok[k], "user"), timeout=30).json()
            assert me["role"] == "user" and me.get("real_role") == k

    def test_client_act_as_ignored(self, tok, ids):
        me = requests.get(f"{B}/auth/me", headers=H(tok["client"], f"lawyer:{ids['lawyer']['lawyer_id']}"), timeout=30).json()
        assert me["role"] == "user" and not me.get("real_role")
        r = requests.get(f"{B}/lawyer/clients", headers=H(tok["client"], f"lawyer:{ids['lawyer']['lawyer_id']}"), timeout=30)
        assert r.status_code == 403

    def test_doctor_act_as_lawyer_ignored(self, tok, ids):
        me = requests.get(f"{B}/auth/me", headers=H(tok["doctor"], f"lawyer:{ids['lawyer']['lawyer_id']}"), timeout=30).json()
        assert me["role"] == "doctor"

    def test_nonexistent_id_409(self, tok):
        for a in ("lawyer:lw_TEST_nope", "doctor:dr_TEST_nope", "foo:bar", "lawyer:"):
            r = requests.get(f"{B}/auth/me", headers=H(tok["admin"], a), timeout=30)
            assert r.status_code == 409 and r.json()["detail"] == "perfil_sem_acesso", (a, r.status_code)


# --- Questionário com modelo rápido
class TestQuizFast:
    def test_quiz_speed_and_json(self, tok):
        h = H(tok["client"])
        t0 = time.time()
        r = requests.post(f"{B}/ai/quiz/start", headers=h, timeout=90)
        times = [round(time.time() - t0, 2)]
        assert r.status_code == 200, r.text[:200]
        d = r.json()
        qid, step = d["quiz_id"], d["step"]
        assert step["tipo"] in ("pergunta", "foto", "resultado")
        answers = ["Tenho 66 anos, sou mulher e trabalhei 20 anos com carteira assinada", "sim", "sim", "nao", "sim", "nao", "sim", "nao", "sim", "nao", "sim", "nao", "sim", "nao", "sim", "nao"]
        steps = [step]
        for a in answers:
            if step["tipo"] == "resultado":
                break
            ans = "pular_foto" if step["tipo"] == "foto" else a
            t0 = time.time()
            r = requests.post(f"{B}/ai/quiz/{qid}/answer", headers=h, json={"answer": ans}, timeout=120)
            times.append(round(time.time() - t0, 2))
            assert r.status_code == 200, r.text[:200]
            step = r.json()["step"]
            assert step["tipo"] in ("pergunta", "foto", "resultado"), step
            if step["tipo"] in ("pergunta", "foto"):
                assert (step.get("texto") or "").strip()
            steps.append(step)
        print("TIMES:", times)
        print("STEPS:", [(s["tipo"], (s.get("texto") or s.get("benefit_key") or "")[:70]) for s in steps])
        print("RESULT:", {k: step.get(k) for k in ("tipo", "benefit_key", "benefit_name")})
        db.quizzes.delete_one({"quiz_id": qid})
        assert step["tipo"] == "resultado"
        assert step.get("benefit_key") and step.get("benefit_name")
