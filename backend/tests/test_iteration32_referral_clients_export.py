# Iteration 32: Indicação Premiada (referral code/apply/reward/credit) + planilha de clientes (clients.csv) + tasks.csv regression
import os, sys, uuid, asyncio, requests, pytest
from unittest import mock
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
CREATED = []


def _login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def _signup(tag, ref=None):
    email = f"test_iter32_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    body = {"email": email, "password": "Teste123!", "name": f"TEST_Iter32 {tag}"}
    if ref is not None:
        body["referral_code"] = ref
    r = requests.post(f"{API}/auth/signup", json=body)
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED.append(d["user"]["user_id"])
    return {"uid": d["user"]["user_id"], "h": {"Authorization": f"Bearer {d['session_token']}"}, "email": email}


def _adh(u):
    return requests.post(f"{API}/adhesion", headers=u["h"], json={"with_lawyer": False, "accepted": True, "authorize_discount": True}, timeout=90)


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    at = _login("alexmelem@hotmail.com", "Melem2003!")
    for uid in CREATED:
        DB.notifications.delete_many({"user_id": uid})
        DB.referrals.delete_many({"friend_id": uid})
        requests.delete(f"{API}/admin/clients/{uid}", headers=at)


@pytest.fixture(scope="module")
def admin_h():
    return _login("equipe@inssfacil.com", "EquipeINSS2026")


@pytest.fixture(scope="module")
def pair():
    a = _signup("A")
    info = requests.get(f"{API}/referral", headers=a["h"]).json()
    b = _signup("B", ref=info["code"])
    return {"a": a, "b": b, "code": info["code"]}


# --- GET /api/referral
class TestReferralInfo:
    def test_info_shape(self, pair):
        r = requests.get(f"{API}/referral", headers=pair["a"]["h"])
        assert r.status_code == 200
        d = r.json()
        assert len(d["code"]) == 6 and d["code"] == pair["code"]
        assert d["link"].endswith(f"/api/conheca?ref={d['code']}")
        assert d["credit"] == 0 and d["bonus"] == 100 and d["friends"] == []
        assert d["can_apply"] is True and d["referred"] is False

    def test_code_stable(self, pair):
        assert requests.get(f"{API}/referral", headers=pair["a"]["h"]).json()["code"] == pair["code"]

    def test_b_referred(self, pair):
        d = requests.get(f"{API}/referral", headers=pair["b"]["h"]).json()
        assert d["referred"] is True and d["can_apply"] is False
        assert DB.users.find_one({"user_id": pair["b"]["uid"]})["referred_by"] == pair["a"]["uid"]

    def test_signup_invalid_code_ignored(self):
        c = _signup("C", ref="ZZZZZZ")
        assert "referred_by" not in DB.users.find_one({"user_id": c["uid"]})

    def test_conheca_shows_code(self, pair):
        r = requests.get(f"{API}/conheca?ref={pair['code']}")
        assert r.status_code == 200 and pair["code"] in r.text and "indicado" in r.text


# --- Reward on adhesion
class TestReward:
    def test_adhesion_rewards_both(self, pair):
        r = _adh(pair["b"])
        assert r.status_code == 200, r.text
        a = DB.users.find_one({"user_id": pair["a"]["uid"]})
        b = DB.users.find_one({"user_id": pair["b"]["uid"]})
        assert a.get("referral_credit") == 100 and b.get("referral_credit") == 100
        assert b.get("referral_rewarded")
        assert DB.notifications.count_documents({"user_id": pair["a"]["uid"], "title": {"$regex": "desconto"}}) == 1
        assert DB.notifications.count_documents({"user_id": pair["b"]["uid"], "title": {"$regex": "indicação"}}) == 1

    def test_a_sees_friend(self, pair):
        d = requests.get(f"{API}/referral", headers=pair["a"]["h"]).json()
        assert d["credit"] == 100 and len(d["friends"]) == 1
        assert d["friends"][0]["name"] == "TEST_Iter32" and d["friends"][0]["bonus"] == 100

    def test_no_duplicate_on_upgrade_or_repeat(self, pair):
        _adh(pair["b"])  # repeat same plan
        r = requests.post(f"{API}/adhesion", headers=pair["b"]["h"], json={"with_lawyer": True, "accepted": True, "authorize_discount": True}, timeout=90)
        assert r.status_code == 200, r.text
        assert DB.users.find_one({"user_id": pair["a"]["uid"]})["referral_credit"] == 100
        assert DB.users.find_one({"user_id": pair["b"]["uid"]})["referral_credit"] == 100
        assert DB.referrals.count_documents({"friend_id": pair["b"]["uid"]}) == 1


# --- POST /api/referral/apply
class TestApply:
    def test_invalid_code(self, pair):
        d = _signup("D")
        r = requests.post(f"{API}/referral/apply", headers=d["h"], json={"code": "ZZZZZZ"})
        assert r.status_code == 400 and r.json()["detail"] == "codigo_invalido"

    def test_own_code(self, pair):
        r = requests.post(f"{API}/referral/apply", headers=pair["a"]["h"], json={"code": pair["code"]})
        assert r.status_code == 400 and r.json()["detail"] == "codigo_invalido"

    def test_already_contracted(self, pair):
        r = requests.post(f"{API}/referral/apply", headers=pair["b"]["h"], json={"code": pair["code"]})
        # B already has adhesion -> ja_contratou (checked before ja_indicado)
        assert r.status_code == 400 and r.json()["detail"] == "ja_contratou"

    def test_success_then_409(self, pair):
        e = _signup("E")
        r = requests.post(f"{API}/referral/apply", headers=e["h"], json={"code": f" {pair['code'].lower()} "})
        assert r.status_code == 200 and r.json()["ok"] is True
        assert DB.users.find_one({"user_id": e["uid"]})["referred_by"] == pair["a"]["uid"]
        r2 = requests.post(f"{API}/referral/apply", headers=e["h"], json={"code": pair["code"]})
        assert r2.status_code == 409 and r2.json()["detail"] == "ja_indicado"

    def test_unauth(self):
        assert requests.post(f"{API}/referral/apply", json={"code": "X"}).status_code == 401


# --- _make_charge credit deduction (in-process, Asaas mocked off; one event loop for motor)
@pytest.fixture(scope="module")
def charges():
    sys.path.insert(0, "/app/backend")
    import server

    async def one(credit, value, kind):
        uid = f"user_test_iter32_{uuid.uuid4().hex[:6]}"
        await server.db.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": "TEST_inproc", "referral_credit": credit, "created_at": server.now_utc()})
        try:
            with mock.patch.object(server, "_asaas_on", return_value=False):
                row = await server._make_charge({"user_id": uid}, None, kind, 1, value, "2026-02-10", "Parcela 1", "http://x")
            return row, (await server.db.users.find_one({"user_id": uid}))["referral_credit"]
        finally:
            await server.db.users.delete_one({"user_id": uid})

    async def all_():
        return {"full": await one(100, 300, "parcela"), "min5": await one(100, 50, "parcela"), "multa": await one(100, 300, "multa"),
                "five": await one(100, 5, "parcela")}
    return asyncio.run(all_())


class TestMakeCharge:
    def test_full_deduction(self, charges):
        row, left = charges["full"]
        assert row["value"] == 200 and left == 0 and "desconto indicação R$ 100,00" in row["description"]

    def test_min_5(self, charges):
        row, left = charges["min5"]
        assert row["value"] == 5 and left == 55 and "R$ 45,00" in row["description"]

    def test_multa_not_deducted(self, charges):
        row, left = charges["multa"]
        assert row["value"] == 300 and left == 100 and "indicação" not in row["description"]

    def test_value_5_untouched(self, charges):
        row, left = charges["five"]
        assert row["value"] == 5 and left == 100


# --- Exports
class TestExports:
    def _link(self, h, kind):
        r = requests.post(f"{API}/admin/{kind}/export-link", headers=h)
        assert r.status_code == 200, r.text
        return r.json()["url"]

    def test_clients_csv(self, admin_h):
        url = self._link(admin_h, "clients")
        r = requests.get(API.rsplit("/api", 1)[0] + url)
        assert r.status_code == 200 and "text/csv" in r.headers["content-type"]
        assert "clientes_ativos_" in r.headers["content-disposition"]
        first = r.content.decode("utf-8-sig").split("\r\n")[0]
        assert first == '"Nome";"E-mail";"CPF";"Telefone";"Benefício";"Plano";"Situação";"Valor pago (R$)";"Em atraso (R$)";"Documentos";"Origem";"ID"'
        n = len(requests.get(f"{API}/admin/clients", headers=admin_h).json())
        assert len(r.content.decode("utf-8-sig").split("\r\n")) - 1 == n
        assert requests.get(API.rsplit("/api", 1)[0] + url).status_code == 403

    def test_tasks_csv(self, admin_h):
        url = self._link(admin_h, "tasks")
        r = requests.get(API.rsplit("/api", 1)[0] + url)
        assert r.status_code == 200
        assert r.content.decode("utf-8-sig").split("\r\n")[0] == '"Nº";"Tarefa";"Cliente";"Desde";"Detalhe";"ID do cliente"'
        assert requests.get(API.rsplit("/api", 1)[0] + url).status_code == 403

    def test_kind_swap(self, admin_h):
        k = self._link(admin_h, "tasks").split("k=")[1]
        assert requests.get(f"{API}/admin/clients.csv?k={k}").status_code == 403
        k2 = self._link(admin_h, "clients").split("k=")[1]
        assert requests.get(f"{API}/admin/tasks.csv?k={k2}").status_code == 403

    def test_client_forbidden(self, pair):
        assert requests.post(f"{API}/admin/clients/export-link", headers=pair["a"]["h"]).status_code == 403


# --- Config validation
class TestConfig:
    def test_bonus_negative(self, admin_h):
        r = requests.put(f"{API}/admin/config", headers=admin_h, json={"referral_bonus": -1})
        assert r.status_code == 400

    def test_bonus_still_100(self, admin_h):
        assert requests.get(f"{API}/admin/config", headers=admin_h).json()["referral_bonus"] == 100
