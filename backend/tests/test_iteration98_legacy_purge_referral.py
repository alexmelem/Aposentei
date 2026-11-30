# Iteration 98: legacy plans purge (one-shot), referral (Indicação = desconto na 1ª compra de créditos), Gemini short last_error
import os
import sys
import uuid
import random
import asyncio
import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, "/app/backend")
load_dotenv("/app/frontend/.env")
BASE_URL = (os.environ.get("EXPO_BACKEND_URL") or os.environ.get("EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
LOOP = asyncio.new_event_loop()
asyncio.set_event_loop(LOOP)
os.chdir("/app/backend")
import server  # noqa: E402


def run(coro):
    return LOOP.run_until_complete(coro)


def cpf_gen():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def signup(tag, pw="TEST_senha123"):
    email = f"test_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE_URL}/api/auth/signup", json={"email": email, "password": pw, "name": f"TEST_{tag} Silva",
                                                        "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    return {"email": email, "pw": pw, "token": d["session_token"], "user_id": d["user"]["user_id"]}


def H(u):
    return {"Authorization": f"Bearer {u['token']}"}


CREATED_USERS = []
ASAAS_IDS = []


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    async def _c():
        async for u in server.db.users.find({"email": {"$regex": r"^test_(purgecli|purgestaff|adh410|refA|refB|refC|refD)_[0-9a-f]{6}@example\.com$"}}, {"_id": 0, "user_id": 1}):
            if u["user_id"] not in CREATED_USERS:
                CREATED_USERS.append(u["user_id"])
        for pid in ASAAS_IDS:
            try:
                await server._asaas("DELETE", f"/payments/{pid}")
            except Exception as e:
                print("asaas delete failed", pid, e)
        for uid in CREATED_USERS:
            for name in await server.db.list_collection_names():
                if name.startswith("system."):
                    continue
                await server.db[name].delete_many({"user_id": uid})
            await server.db.referrals.delete_many({"$or": [{"referrer_id": uid}, {"friend_id": uid}]})
    run(_c())


# ---------------- Legacy plans purge
class TestLegacyPurge:
    def test_purge_flow(self):
        db = server.db
        marker = run(db.launch_cleanups.find_one({"_id": server.LEGACY_PURGE_ID}))
        assert marker is not None, "marker should exist before test"
        for c in ("adhesions", "billings", "debit_auth", "rescissions"):
            assert run(db[c].count_documents({})) == 0, f"{c} not empty before test - abort to protect real data"
        cli = signup("purgecli")
        staff = signup("purgestaff")
        CREATED_USERS.extend([cli["user_id"], staff["user_id"]])
        r = requests.put(f"{BASE_URL}/api/profile", headers=H(cli), json={"cpf": cpf_gen(), "name": "TEST_Cliente Antigo", "cidade": "Sao Paulo"}, timeout=30)
        assert r.status_code == 200, r.text

        async def seed():
            await db.users.update_one({"user_id": staff["user_id"]}, {"$set": {"role": "lawyer", "cpf": cpf_gen(), "cidade": "Rio"}})
            for u in (cli, staff):
                uid = u["user_id"]
                await db.adhesions.insert_one({"adhesion_id": f"TEST_adh_{uid}", "user_id": uid, "with_lawyer": True, "created_at": server.now_utc()})
                await db.billings.insert_one({"user_id": uid, "payments": [{"asaas_payment_id": f"pay_TEST_{uuid.uuid4().hex[:8]}", "status": "PENDING"}]})
                await db.debit_auth.insert_one({"user_id": uid, "TEST": True})
                await db.rescissions.insert_one({"user_id": uid, "TEST": True})
                await db.documents.insert_one({"doc_id": f"TEST_doc_{uid}", "user_id": uid, "kind": "rg", "filename": "TEST.jpg"})
                await db.triages.insert_one({"triage_id": f"TEST_tri_{uid}", "user_id": uid, "answers": {}, "created_at": server.now_utc()})
        run(seed())
        run(db.launch_cleanups.delete_one({"_id": server.LEGACY_PURGE_ID}))
        try:
            run(server._legacy_plans_purge_once())
            # client: only login fields left
            u = run(db.users.find_one({"user_id": cli["user_id"]}, {"_id": 0}))
            print("client keys after purge:", sorted(u.keys()))
            assert set(u.keys()) <= server._LOGIN_FIELDS, u.keys()
            assert "name" not in u and "cpf" not in u and "phone" not in u
            for name in run(db.list_collection_names()):
                if name in ("users", "audit_log") or name.startswith("system."):
                    continue
                n = run(db[name].count_documents({"user_id": cli["user_id"]}))
                assert n == 0 or name in ("user_sessions", "sessions"), f"{name} still has {n} docs for purged client"
            # login still works
            r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": cli["email"], "password": cli["pw"]}, timeout=30)
            assert r.status_code == 200, f"login after purge failed {r.status_code} {r.text}"
            cli["token"] = r.json()["session_token"]
            assert requests.get(f"{BASE_URL}/api/auth/me", headers=H(cli), timeout=30).status_code == 200
            # staff: only plan collections deleted
            s = run(db.users.find_one({"user_id": staff["user_id"]}, {"_id": 0}))
            assert s.get("role") == "lawyer" and s.get("cpf") and s.get("name") and s.get("phone")
            for c in ("adhesions", "billings", "debit_auth", "rescissions"):
                assert run(db[c].count_documents({"user_id": staff["user_id"]})) == 0
            assert run(db.documents.count_documents({"user_id": staff["user_id"]})) == 1
            assert run(db.triages.count_documents({"user_id": staff["user_id"]})) == 1
            m = run(db.launch_cleanups.find_one({"_id": server.LEGACY_PURGE_ID}))
            print("report:", m.get("report"))
            assert m.get("done_at") and m["report"]["users"] >= 1 and m["report"]["staff_plan_only"] >= 1
            # does not run again
            run(db.adhesions.insert_one({"adhesion_id": "TEST_adh_again", "user_id": cli["user_id"]}))
            run(server._legacy_plans_purge_once())
            assert run(db.adhesions.count_documents({"user_id": cli["user_id"]})) == 1, "purge ran twice"
        finally:
            run(db.adhesions.delete_many({"user_id": {"$in": [cli["user_id"], staff["user_id"]]}}))
            run(db.launch_cleanups.replace_one({"_id": server.LEGACY_PURGE_ID}, marker, upsert=True))
            assert run(db.launch_cleanups.find_one({"_id": server.LEGACY_PURGE_ID})) is not None

    def test_adhesion_endpoint_closed(self):
        u = signup("adh410")
        CREATED_USERS.append(u["user_id"])
        r = requests.post(f"{BASE_URL}/api/adhesion", headers=H(u), json={"with_lawyer": True, "accepted": True, "authorize_discount": True}, timeout=30)
        assert r.status_code == 410, r.text


# ---------------- Referral
class TestReferral:
    def test_referral_flow(self):
        db = server.db
        a = signup("refA")
        b = signup("refB")
        CREATED_USERS.extend([a["user_id"], b["user_id"]])
        ra = requests.get(f"{BASE_URL}/api/referral", headers=H(a), timeout=30)
        assert ra.status_code == 200, ra.text
        ja = ra.json()
        print("referral A:", {k: ja.get(k) for k in ("pct", "earned", "price", "can_apply", "discount_pending", "code")})
        assert ja["pct"] == 20 and ja["earned"] == 0 and ja["price"] > 0 and ja["can_apply"] is True and ja["discount_pending"] is False
        price = ja["price"]
        # invalid / own code
        assert requests.post(f"{BASE_URL}/api/referral/apply", headers=H(a), json={"code": ja["code"]}, timeout=30).json().get("detail") == "codigo_proprio"
        assert requests.post(f"{BASE_URL}/api/referral/apply", headers=H(b), json={"code": "ZZZZZZ9"}, timeout=30).status_code == 400
        r = requests.post(f"{BASE_URL}/api/referral/apply", headers=H(b), json={"code": ja["code"]}, timeout=30)
        assert r.status_code == 200, r.text
        jb = requests.get(f"{BASE_URL}/api/referral", headers=H(b), timeout=30).json()
        assert jb["discount_pending"] is True and jb["can_apply"] is False and jb["referred"] is True
        # buy needs CPF
        assert requests.put(f"{BASE_URL}/api/profile", headers=H(b), json={"cpf": cpf_gen()}, timeout=30).status_code == 200
        r1 = requests.post(f"{BASE_URL}/api/credits/buy", headers=H(b), json={"qty": 1}, timeout=60)
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        ASAAS_IDS.append(d1["asaas_payment_id"])
        print("buy1:", d1["value"], d1["referral_pct"])
        assert abs(d1["value"] - round(price * 0.8, 2)) < 0.01 and d1["referral_pct"] == 20
        led = run(db.credit_ledger.find_one({"entry_id": d1["entry_id"]}))
        assert led and led["referral_pct"] == 20 and abs(led["value"] - round(price * 0.8, 2)) < 0.01
        a_before = int(run(db.users.find_one({"user_id": a["user_id"]})).get("ai_credits") or 0)
        run(server._credits_mark_paid({"id": d1["asaas_payment_id"]}))
        ua = run(db.users.find_one({"user_id": a["user_id"]}))
        assert int(ua.get("ai_credits") or 0) == a_before + 1
        assert run(db.credit_ledger.count_documents({"user_id": a["user_id"], "kind": "BONUS_INDICACAO"})) == 1
        assert int(run(db.users.find_one({"user_id": b["user_id"]})).get("ai_credits") or 0) == 1
        ja2 = requests.get(f"{BASE_URL}/api/referral", headers=H(a), timeout=30).json()
        assert ja2["earned"] == 1
        # after paid purchase: apply blocked
        r = requests.post(f"{BASE_URL}/api/referral/apply", headers=H(b), json={"code": ja["code"]}, timeout=30)
        assert r.status_code == 400 and r.json().get("detail") == "ja_contratou", r.text
        jb2 = requests.get(f"{BASE_URL}/api/referral", headers=H(b), timeout=30).json()
        assert jb2["discount_pending"] is False and jb2["can_apply"] is False
        # second purchase: full price, no new bonus
        r2 = requests.post(f"{BASE_URL}/api/credits/buy", headers=H(b), json={"qty": 1}, timeout=60)
        assert r2.status_code == 200, r2.text
        d2 = r2.json()
        ASAAS_IDS.append(d2["asaas_payment_id"])
        print("buy2:", d2["value"], d2["referral_pct"])
        assert abs(d2["value"] - price) < 0.01 and not d2["referral_pct"]
        run(server._credits_mark_paid({"id": d2["asaas_payment_id"]}))
        assert int(run(db.users.find_one({"user_id": a["user_id"]})).get("ai_credits") or 0) == a_before + 1
        assert run(db.credit_ledger.count_documents({"user_id": a["user_id"], "kind": "BONUS_INDICACAO"})) == 1

    def test_new_user_apply_after_paid_blocked(self):
        # a user with paid purchase (no referral) cannot apply code afterwards
        db = server.db
        a = signup("refC")
        c = signup("refD")
        CREATED_USERS.extend([a["user_id"], c["user_id"]])
        code = requests.get(f"{BASE_URL}/api/referral", headers=H(a), timeout=30).json()["code"]
        run(db.credit_ledger.insert_one({"entry_id": f"cl_TEST_{uuid.uuid4().hex[:6]}", "user_id": c["user_id"], "kind": "RECARGA_B2C", "qty": 1, "value": 1, "status": "pago"}))
        assert requests.get(f"{BASE_URL}/api/referral", headers=H(c), timeout=30).json()["can_apply"] is False
        r = requests.post(f"{BASE_URL}/api/referral/apply", headers=H(c), json={"code": code}, timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "ja_contratou"


# ---------------- Gemini short last_error
class TestGeminiShortError:
    def test_short_messages(self):
        db = server.db
        orig = run(db.app_settings.find_one({"key": "gemini_own"}))
        try:
            if not orig:
                run(db.app_settings.insert_one({"key": "gemini_own", "TEST": True}))
            run(db.app_settings.update_one({"key": "gemini_own"}, {"$set": {"warned_at": server.now_utc()}}))
            cases = [("400 API key not valid. Please pass a valid API key. " + "x" * 400, "Chave inválida ou revogada"),
                     ("429 RESOURCE_EXHAUSTED quota exceeded", "Limite da assinatura atingido"),
                     ("Connection reset by peer", "Gemini fora do ar ou sem resposta")]
            for msg, exp in cases:
                run(server._gemini_own_failed(Exception(msg)))
                g = run(db.app_settings.find_one({"key": "gemini_own"}))
                assert g["last_error"] == exp, g["last_error"]
        finally:
            if orig:
                run(db.app_settings.replace_one({"key": "gemini_own"}, orig))
            else:
                run(db.app_settings.delete_one({"key": "gemini_own", "TEST": True}))
