# Iteration 10: fixed-price plans (guiado 2500 / jurídico 6000 / upgrade +3000) in 12x, billing only after benefit granted
import os
import uuid
import pytest
import requests
from pathlib import Path
from pymongo import MongoClient


def _base():
    url = os.environ.get("EXPO_BACKEND_URL")
    if not url:
        for line in Path("/app/frontend/.env").read_text().splitlines():
            if line.startswith("EXPO_BACKEND_URL=") or line.startswith("EXPO_PUBLIC_BACKEND_URL="):
                url = line.split("=", 1)[1].strip().strip('"')
                break
    return url.rstrip("/")


def _env(key):
    for line in Path("/app/backend/.env").read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')


BASE = _base()
ADMIN = {"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}
CREATED_USERS = []


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


def _signup():
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_Fixed"}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED_USERS.append(d["user"]["user_id"])
    return d["session_token"], d["user"]["user_id"]


def _adh(tok, lawyer):
    return requests.post(f"{BASE}/api/adhesion", headers=_h(tok), json={"with_lawyer": lawyer, "accepted": True, "authorize_discount": True}, timeout=60)


@pytest.fixture(scope="module")
def admin_tok():
    r = requests.post(f"{BASE}/api/auth/login", json=ADMIN, timeout=30)
    if r.status_code != 200:
        pytest.skip("admin login failed")
    return r.json()["session_token"]


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    db = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]
    for uid in CREATED_USERS:
        for c in ("triages", "adhesions", "user_sessions", "documents", "cases", "billings", "notifications", "legal_docs"):
            db[c].delete_many({"user_id": uid})
        db.billing_locks.delete_many({"_id": {"$regex": f"^{uid}:"}})
        db.users.delete_one({"user_id": uid})


# Config
class TestConfig:
    def test_public_config_prices(self):
        c = requests.get(f"{BASE}/api/config", timeout=30).json()
        assert c["price_self"] == 2500 and c["price_lawyer"] == 6000 and c["price_upgrade"] == 3000 and c["installments"] == 12
        assert "fee_self_pct" not in c and "fee_lawyer_pct" not in c

    def test_admin_config_validation(self, admin_tok):
        cur = requests.get(f"{BASE}/api/admin/config", headers=_h(admin_tok), timeout=30).json()
        for k, bad in (("price_self", 0), ("price_lawyer", "abc"), ("price_upgrade", -5), ("installments", 0)):
            r = requests.put(f"{BASE}/api/admin/config", headers=_h(admin_tok), json={k: bad}, timeout=30)
            assert r.status_code == 400 and r.json()["detail"] == f"{k}_invalido", (k, r.text)
        r = requests.put(f"{BASE}/api/admin/config", headers=_h(admin_tok), json={"price_self": "2600,50"}, timeout=30)
        assert r.status_code == 200 and r.json()["price_self"] == 2600.5
        r = requests.put(f"{BASE}/api/admin/config", headers=_h(admin_tok),
                         json={"price_self": cur["price_self"], "price_lawyer": cur["price_lawyer"], "price_upgrade": cur["price_upgrade"]}, timeout=30)
        assert r.status_code == 200 and r.json()["price_self"] == cur["price_self"]

    def test_client_cannot_put_config(self):
        tok, _ = _signup()
        r = requests.put(f"{BASE}/api/admin/config", headers=_h(tok), json={"price_self": 1}, timeout=30)
        assert r.status_code in (401, 403)


# Adhesion
class TestAdhesion:
    def test_guiado_then_upgrade_then_downgrade_blocked(self):
        tok, _ = _signup()
        r = _adh(tok, False)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["plan"] == "guiado" and d["price"] == 2500 and d["installment_value"] == 208.33 and d["installments"] == 12
        r = _adh(tok, True)
        d = r.json()
        assert r.status_code == 200 and d["upgraded"] is True and d["price"] == 5500
        assert d["installment_value"] == 458.33 and d["upgrade_installment_value"] == 250
        g = requests.get(f"{BASE}/api/adhesion", headers=_h(tok), timeout=30).json()
        assert g["plan"] == "juridico" and g["price"] == 5500
        r = _adh(tok, False)
        assert r.status_code == 400 and r.json()["detail"] == "ja_no_plano_completo"

    def test_direct_lawyer(self):
        tok, _ = _signup()
        d = _adh(tok, True).json()
        assert d["plan"] == "juridico" and d["price"] == 6000 and d["installment_value"] == 500.0 and not d.get("upgraded")

    def test_idempotent_same_plan(self):
        tok, _ = _signup()
        a = _adh(tok, False).json()
        b = _adh(tok, False).json()
        assert a["adhesion_id"] == b["adhesion_id"]


# Billing
class TestBilling:
    def test_full_billing_flow_with_upgrade(self, admin_tok):
        tok, uid = _signup()
        assert _adh(tok, False).status_code == 200
        r = requests.post(f"{BASE}/api/admin/clients/{uid}/cobrar", headers=_h(admin_tok), timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "beneficio_nao_concedido"
        # non admin
        r = requests.post(f"{BASE}/api/admin/clients/{uid}/cobrar", headers=_h(tok), timeout=30)
        assert r.status_code == 403
        assert requests.get(f"{BASE}/api/billing", headers=_h(tok), timeout=30).json() is None
        r = requests.post(f"{BASE}/api/admin/clients/{uid}/case-update", headers=_h(admin_tok), json={"status": "deferido"}, timeout=30)
        assert r.status_code == 200
        r = requests.post(f"{BASE}/api/admin/clients/{uid}/cobrar", headers=_h(admin_tok), timeout=60)
        assert r.status_code == 200, r.text
        pays = r.json()["payments"]
        assert len(pays) == 12 and round(sum(p["value"] for p in pays), 2) == 2500
        assert [p["installment_number"] for p in pays] == list(range(1, 13))
        assert all("parcela" in p["description"] for p in pays)
        r = requests.post(f"{BASE}/api/admin/clients/{uid}/cobrar", headers=_h(admin_tok), timeout=30)
        assert r.status_code == 409 and r.json()["detail"] == "ja_cobrado"
        # client sees billing
        b = requests.get(f"{BASE}/api/billing", headers=_h(tok), timeout=30).json()
        assert len(b["payments"]) == 12 and "asaas_customer_id" not in b
        # upgrade -> +12 x 250
        assert _adh(tok, True).json()["price"] == 5500
        r = requests.post(f"{BASE}/api/admin/clients/{uid}/cobrar", headers=_h(admin_tok), timeout=60)
        assert r.status_code == 200, r.text
        pays = r.json()["payments"]
        assert len(pays) == 24
        new = pays[12:]
        assert all(p["value"] == 250 for p in new) and [p["installment_number"] for p in new] == list(range(13, 25))
        assert round(sum(p["value"] for p in pays), 2) == 5500
        r = requests.post(f"{BASE}/api/admin/clients/{uid}/cobrar", headers=_h(admin_tok), timeout=30)
        assert r.status_code == 409
        # admin client detail + finance
        r = requests.get(f"{BASE}/api/admin/clients/{uid}", headers=_h(admin_tok), timeout=30)
        assert r.status_code == 200 and r.json()["adhesion"]["price"] == 5500 and len(r.json()["billing"]["payments"]) == 24
        r = requests.get(f"{BASE}/api/admin/finance", headers=_h(admin_tok), timeout=60)
        assert r.status_code == 200, r.text
        row = [c for c in r.json()["clients"] if c["user_id"] == uid][0]
        assert row["total"] == 5500 and row["count"] == 24

    def test_lawyer_billing_exact_sum(self, admin_tok):
        tok, uid = _signup()
        _adh(tok, True)
        requests.post(f"{BASE}/api/admin/clients/{uid}/case-update", headers=_h(admin_tok), json={"status": "deferido"}, timeout=30)
        r = requests.post(f"{BASE}/api/admin/clients/{uid}/cobrar", headers=_h(admin_tok), timeout=60)
        assert r.status_code == 200, r.text
        pays = r.json()["payments"]
        assert len(pays) == 12 and all(p["value"] == 500 for p in pays)

    def test_no_adhesion(self, admin_tok):
        _, uid = _signup()
        r = requests.post(f"{BASE}/api/admin/clients/{uid}/cobrar", headers=_h(admin_tok), timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "cliente_sem_adesao"

    def test_removed_endpoints(self, admin_tok):
        _, uid = _signup()
        for p in ("retroativo", "mensalidades"):
            r = requests.post(f"{BASE}/api/admin/clients/{uid}/{p}", headers=_h(admin_tok), json={}, timeout=30)
            assert r.status_code in (404, 405)
