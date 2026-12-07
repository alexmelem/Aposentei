# Iteração 84: retest — /auth/profiles e X-Act-As com session token (Google), token revogado -> 401,
# audit_log 'act_as' em POST, tempo da etapa final do questionário
import time, uuid
from datetime import datetime, timezone, timedelta
import pytest, requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
_fe = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0]
B = _fe.rstrip('/') + "/api"

ADMIN = ("equipe@inssfacil.com", "EquipeINSS2026")
DOCTOR = ("medico@aposentei.com", "Medico2026")
CLIENT = ("teste@inssfacil.com", "teste123")


def _login(cred):
    r = requests.post(f"{B}/auth/login", json={"email": cred[0], "password": cred[1]}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {cred[0]}: {r.status_code}")
    return r.json()["session_token"], r.json()["user"]["user_id"]


def H(tok, act=None):
    h = {"Authorization": f"Bearer {tok}"}
    if act is not None:
        h["X-Act-As"] = act
    return h


@pytest.fixture(scope="module")
def sessions():
    """Temporary Google-like session tokens (db.user_sessions) for admin + doctor; removed by token afterwards."""
    adm = db.users.find_one({"email": ADMIN[0]}, {"_id": 0, "user_id": 1})
    doc = db.users.find_one({"email": DOCTOR[0]}, {"_id": 0, "user_id": 1})
    out = {}
    for k, u in (("admin", adm), ("doctor", doc)):
        t = f"TEST_sess84_{uuid.uuid4().hex}"
        db.user_sessions.insert_one({"session_token": t, "user_id": u["user_id"], "expires_at": datetime.now(timezone.utc) + timedelta(hours=1), "created_at": datetime.now(timezone.utc)})
        out[k] = (t, u["user_id"])
    yield out
    for t, _ in out.values():
        db.user_sessions.delete_one({"session_token": t})
        db.revoked_tokens.delete_one({"token": t})


@pytest.fixture(scope="module")
def lawyer_id():
    l = db.lawyers.find_one({"lawyer_id": "lw_carlos_mendes"}, {"_id": 0, "lawyer_id": 1, "user_id": 1})
    return l


# --- Session token (Google) com /auth/profiles e X-Act-As
class TestSessionToken:
    def test_profiles_admin_session(self, sessions):
        r = requests.get(f"{B}/auth/profiles", headers=H(sessions["admin"][0]), timeout=30)
        assert r.status_code == 200, r.text[:200]
        p = r.json()["profiles"]
        assert p[0]["kind"] == "admin" and p[1]["key"] == "user"
        assert any(x["key"].startswith("lawyer:") for x in p)

    def test_profiles_doctor_session(self, sessions):
        r = requests.get(f"{B}/auth/profiles", headers=H(sessions["doctor"][0]), timeout=30)
        assert r.status_code == 200, r.text[:200]
        assert [x["key"] for x in r.json()["profiles"]] == ["", "user"]

    def test_session_act_as_user(self, sessions):
        for k in ("admin", "doctor"):
            r = requests.get(f"{B}/auth/me", headers=H(sessions[k][0], "user"), timeout=30)
            assert r.status_code == 200
            j = r.json()
            assert j["role"] == "user" and j.get("real_role") == k, (k, j.get("role"), j.get("real_role"))

    def test_session_admin_as_lawyer(self, sessions, lawyer_id):
        r = requests.get(f"{B}/auth/me", headers=H(sessions["admin"][0], f"lawyer:{lawyer_id['lawyer_id']}"), timeout=30)
        assert r.status_code == 200
        j = r.json()
        assert j["role"] == "lawyer" and j["user_id"] == lawyer_id["user_id"] and j.get("real_role") == "admin"
        r2 = requests.get(f"{B}/lawyer/clients", headers=H(sessions["admin"][0], f"lawyer:{lawyer_id['lawyer_id']}"), timeout=30)
        assert r2.status_code == 200


# --- Token revogado depois de /auth/logout
class TestRevoked:
    def test_profiles_after_logout_401(self):
        tok, _ = _login(DOCTOR)
        assert requests.get(f"{B}/auth/profiles", headers=H(tok), timeout=30).status_code == 200
        assert requests.post(f"{B}/auth/logout", headers=H(tok), timeout=30).status_code == 200
        r = requests.get(f"{B}/auth/profiles", headers=H(tok), timeout=30)
        assert r.status_code == 401, (r.status_code, r.text[:100])
        db.revoked_tokens.delete_one({"token": tok})

    def test_session_profiles_after_logout_401(self):
        u = db.users.find_one({"email": DOCTOR[0]}, {"_id": 0, "user_id": 1})
        t = f"TEST_sess84_{uuid.uuid4().hex}"
        db.user_sessions.insert_one({"session_token": t, "user_id": u["user_id"], "expires_at": datetime.now(timezone.utc) + timedelta(hours=1), "created_at": datetime.now(timezone.utc)})
        try:
            assert requests.post(f"{B}/auth/logout", headers=H(t), timeout=30).status_code == 200
            r = requests.get(f"{B}/auth/profiles", headers=H(t), timeout=30)
            assert r.status_code == 401
        finally:
            db.user_sessions.delete_one({"session_token": t}); db.revoked_tokens.delete_one({"token": t})


# --- audit_log 'act_as' em POST (equipe agindo como advogado/médico)
class TestAudit:
    def _post_and_check(self, tok, admin_uid, act, target_uid):
        since = datetime.now(timezone.utc) - timedelta(seconds=2)
        # POST harmless (quiz inexistente -> 404) — o audit é gravado no get_user antes do handler
        r = requests.post(f"{B}/ai/quiz/qz_TEST84_nonexistent/answer", headers=H(tok, act), json={"answer": "sim"}, timeout=30)
        assert r.status_code == 404, r.text[:100]
        rec = db.audit_log.find_one({"action": "act_as", "as": act, "by": admin_uid, "method": "POST", "created_at": {"$gte": since}}, {"_id": 1, "target_user_id": 1})
        assert rec, "no audit_log act_as record"
        assert rec["target_user_id"] == target_uid
        db.audit_log.delete_one({"_id": rec["_id"]})

    def test_audit_admin_as_lawyer(self, lawyer_id):
        tok, uid = _login(ADMIN)
        self._post_and_check(tok, uid, f"lawyer:{lawyer_id['lawyer_id']}", lawyer_id["user_id"])

    def test_audit_admin_as_doctor(self):
        d = db.doctors.find_one({"user_id": {"$exists": True, "$ne": None}}, {"_id": 0, "doctor_id": 1, "user_id": 1})
        if not d:
            pytest.skip("no doctor with user_id")
        tok, uid = _login(ADMIN)
        self._post_and_check(tok, uid, f"doctor:{d['doctor_id']}", d["user_id"])

    def test_no_audit_on_get(self, lawyer_id):
        tok, uid = _login(ADMIN)
        since = datetime.now(timezone.utc) - timedelta(seconds=1)
        requests.get(f"{B}/auth/me", headers=H(tok, f"lawyer:{lawyer_id['lawyer_id']}"), timeout=30)
        assert db.audit_log.count_documents({"action": "act_as", "by": uid, "method": "GET", "created_at": {"$gte": since}}) == 0


# --- Questionário: tempo da etapa final
class TestQuizFinal:
    def test_quiz_final_step_time(self):
        tok, _ = _login(CLIENT)
        h = H(tok)
        r = requests.post(f"{B}/ai/quiz/start", headers=h, timeout=90)
        assert r.status_code == 200
        qid, step = r.json()["quiz_id"], r.json()["step"]
        answers = ["Tenho 66 anos, sou mulher e trabalhei 20 anos com carteira assinada"] + ["sim", "nao"] * 8
        times = []
        try:
            for a in answers:
                if step["tipo"] == "resultado":
                    break
                ans = "pular_foto" if step["tipo"] == "foto" else a
                t0 = time.time()
                r = requests.post(f"{B}/ai/quiz/{qid}/answer", headers=h, json={"answer": ans}, timeout=120)
                times.append(round(time.time() - t0, 2))
                assert r.status_code == 200, r.text[:200]
                step = r.json()["step"]
            print("TIMES:", times, "FINAL:", times[-1] if times else None, step.get("benefit_key"))
            assert step["tipo"] == "resultado" and step.get("benefit_key")
            assert times[-1] < 12, f"final step took {times[-1]}s"
        finally:
            db.quizzes.delete_one({"quiz_id": qid})
