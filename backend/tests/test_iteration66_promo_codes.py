# Iteration 66: Códigos de desconto da equipe (promo codes) — admin CRUD, check, signup, adhesion.
import os
import uuid
from datetime import datetime, timedelta

import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
MONGO = MongoClient(os.environ.get("MONGO_URL"))[os.environ.get("DB_NAME")]

CREATED_USERS = []
CREATED_CODES = []


def _login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["session_token"]}


def _signup(tag, referral=None):
    email = f"TEST_it66_{tag}_{uuid.uuid4().hex[:6]}@exemplo.com"
    body = {"email": email, "password": "teste123", "name": f"TEST Iter66 {tag}", "phone": "(91) 98806-5060"}
    if referral:
        body["referral_code"] = referral
    r = requests.post(f"{API}/auth/signup", json=body, timeout=30)
    assert r.status_code == 200, r.text
    CREATED_USERS.append(r.json()["user"]["user_id"])
    return {"Authorization": "Bearer " + r.json()["session_token"]}, r.json()["user"]["user_id"]


def _code(tag):
    c = f"TESTP{tag}{uuid.uuid4().hex[:6].upper()}"[:20]
    CREATED_CODES.append(c)
    return c


def _adh(h, with_lawyer, promo=None):
    body = {"with_lawyer": with_lawyer, "accepted": True, "authorize_discount": True}
    if promo is not None:
        body["promo_code"] = promo
    r = requests.post(f"{API}/adhesion", json=body, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(scope="module")
def admin_h():
    h = _login("equipe@inssfacil.com", "EquipeINSS2026")
    yield h
    for uid in CREATED_USERS:
        d = requests.delete(f"{API}/admin/clients/{uid}", headers=h, timeout=60)
        print("cleanup user", uid, d.status_code)
    for c in CREATED_CODES:
        MONGO.promo_codes.delete_one({"code": c})


@pytest.fixture(scope="module")
def cfg(admin_h):
    r = requests.get(f"{API}/admin/config", headers=admin_h, timeout=30)
    assert r.status_code == 200
    return r.json()


@pytest.fixture(scope="module")
def code20(admin_h):
    c = _code("A")
    r = requests.post(f"{API}/admin/promo-codes", json={"code": c.lower(), "pct": 20, "note": "TEST parceiro"}, headers=admin_h, timeout=30)
    assert r.status_code == 200, r.text
    return c


# ---- Admin CRUD
class TestAdminPromo:
    def test_create_normalizes_and_returns(self, admin_h, code20):
        items = requests.get(f"{API}/admin/promo-codes", headers=admin_h, timeout=30).json()
        p = next(x for x in items if x["code"] == code20)
        assert p["pct"] == 20 and p["active"] is True and p["valid_until"] is None
        assert p["uses"] == 0 and p["expired"] is False and "_id" not in p

    def test_duplicate_409(self, admin_h, code20):
        r = requests.post(f"{API}/admin/promo-codes", json={"code": code20, "pct": 10}, headers=admin_h, timeout=30)
        assert r.status_code == 409 and "codigo_ja_existe" in r.text

    def test_duplicate_with_user_referral_code_409(self, admin_h):
        ref = MONGO.users.find_one({"referral_code": {"$exists": True, "$ne": None}}, {"_id": 0, "referral_code": 1})
        if not ref:
            pytest.skip("no referral codes")
        r = requests.post(f"{API}/admin/promo-codes", json={"code": ref["referral_code"], "pct": 10}, headers=admin_h, timeout=30)
        assert r.status_code == 409

    @pytest.mark.parametrize("body,detail", [
        ({"code": "AB", "pct": 10}, "codigo_invalido"),
        ({"code": "TESTPXX1", "pct": 0}, "percentual_invalido"),
        ({"code": "TESTPXX2", "pct": 95}, "percentual_invalido"),
        ({"code": "TESTPXX3"}, "percentual_invalido"),
        ({"code": "TESTPXX4", "pct": 10, "valid_until": "31/12/2030"}, "data_invalida"),
    ])
    def test_validation_400(self, admin_h, body, detail):
        r = requests.post(f"{API}/admin/promo-codes", json=body, headers=admin_h, timeout=30)
        assert r.status_code == 400 and detail in r.text, r.text

    def test_non_admin_forbidden(self):
        h, _ = _signup("nonadmin")
        assert requests.get(f"{API}/admin/promo-codes", headers=h, timeout=30).status_code in (401, 403)
        assert requests.post(f"{API}/admin/promo-codes", json={"code": "TESTPHACK", "pct": 50}, headers=h, timeout=30).status_code in (401, 403)

    def test_patch_and_404(self, admin_h):
        c = _code("B")
        assert requests.post(f"{API}/admin/promo-codes", json={"code": c, "pct": 15, "valid_until": "2030-01-01"}, headers=admin_h, timeout=30).status_code == 200
        r = requests.patch(f"{API}/admin/promo-codes/{c}", json={"pct": 30, "valid_until": ""}, headers=admin_h, timeout=30)
        assert r.status_code == 200
        p = next(x for x in requests.get(f"{API}/admin/promo-codes", headers=admin_h, timeout=30).json() if x["code"] == c)
        assert p["pct"] == 30 and p["valid_until"] is None
        assert requests.patch(f"{API}/admin/promo-codes/{c}", json={"pct": 0}, headers=admin_h, timeout=30).status_code == 400
        assert requests.patch(f"{API}/admin/promo-codes/NOPE{uuid.uuid4().hex[:6]}", json={"active": False}, headers=admin_h, timeout=30).status_code == 404


# ---- Public check
class TestPromoCheck:
    def test_check_active_expired_disabled(self, admin_h, code20):
        h, _ = _signup("chk")
        r = requests.get(f"{API}/promo-codes/{code20.lower()}", headers=h, timeout=30)
        assert r.status_code == 200 and r.json() == {"code": code20, "pct": 20}
        assert requests.get(f"{API}/promo-codes/{code20}", timeout=30).status_code == 401
        assert requests.get(f"{API}/promo-codes/NOPE{uuid.uuid4().hex[:6]}", headers=h, timeout=30).status_code == 404
        exp = _code("E")
        yday = (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d")
        requests.post(f"{API}/admin/promo-codes", json={"code": exp, "pct": 25, "valid_until": yday}, headers=admin_h, timeout=30)
        assert requests.get(f"{API}/promo-codes/{exp}", headers=h, timeout=30).status_code == 404
        p = next(x for x in requests.get(f"{API}/admin/promo-codes", headers=admin_h, timeout=30).json() if x["code"] == exp)
        assert p["expired"] is True
        off = _code("O")
        requests.post(f"{API}/admin/promo-codes", json={"code": off, "pct": 25}, headers=admin_h, timeout=30)
        requests.patch(f"{API}/admin/promo-codes/{off}", json={"active": False}, headers=admin_h, timeout=30)
        assert requests.get(f"{API}/promo-codes/{off}", headers=h, timeout=30).status_code == 404
        requests.patch(f"{API}/admin/promo-codes/{off}", json={"active": True}, headers=admin_h, timeout=30)
        assert requests.get(f"{API}/promo-codes/{off}", headers=h, timeout=30).status_code == 200


# ---- Signup + adhesion
class TestAdhesionPromo:
    def test_signup_inherits_and_juridico(self, admin_h, cfg, code20):
        h, uid = _signup("sj", referral=code20.lower())
        assert MONGO.users.find_one({"user_id": uid})["promo_code"] == code20
        assert requests.get(f"{API}/my-promo", headers=h, timeout=30).json() == {"code": code20, "pct": 20}
        a = _adh(h, True)
        exp_price = round(float(cfg["price_lawyer"]) * 0.8, 2)
        assert a["price"] == exp_price, a
        assert a["installment_value"] == round(exp_price / a["installments"], 2)
        assert a["promo_code"] == code20 and a["promo_pct"] == 20
        assert a["retro_pct"] == round(float(cfg.get("retro_pct", 20)) * 0.8, 2)
        g = requests.get(f"{API}/adhesion", headers=h, timeout=30).json()
        assert g["price"] == exp_price and g["promo_code"] == code20
        p = next(x for x in requests.get(f"{API}/admin/promo-codes", headers=admin_h, timeout=30).json() if x["code"] == code20)
        assert p["uses"] >= 1

    def test_body_promo_guiado_then_upgrade(self, admin_h, cfg):
        c = _code("G")
        requests.post(f"{API}/admin/promo-codes", json={"code": c, "pct": 10}, headers=admin_h, timeout=30)
        h, _ = _signup("bg")
        assert requests.get(f"{API}/my-promo", headers=h, timeout=30).json() is None
        a = _adh(h, False, promo=c.lower())
        assert a["price"] == round(float(cfg["price_self"]) * 0.9, 2) and a["promo_pct"] == 10, a
        assert a["retro_pct"] == round(float(cfg.get("retro_pct_self", 10)) * 0.9, 2)
        up = _adh(h, True)
        print("upgrade", up)
        assert up["promo_code"] == c and up["upgraded"] is True
        extra = round(float(cfg["price_upgrade"]) * 0.9, 2)
        assert up["price"] == round(a["price"] + extra, 2), up
        assert up["retro_pct"] == round(float(cfg.get("retro_pct", 20)) * 0.9, 2)

    def test_expired_and_disabled_not_applied(self, admin_h, cfg):
        exp = _code("X")
        yday = (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d")
        requests.post(f"{API}/admin/promo-codes", json={"code": exp, "pct": 30, "valid_until": yday}, headers=admin_h, timeout=30)
        h, _ = _signup("exp")
        a = _adh(h, True, promo=exp)
        assert a["price"] == float(cfg["price_lawyer"]) and not a.get("promo_code"), a
        # disabled after signup -> not inherited
        off = _code("D")
        requests.post(f"{API}/admin/promo-codes", json={"code": off, "pct": 30}, headers=admin_h, timeout=30)
        h2, _ = _signup("off", referral=off)
        requests.patch(f"{API}/admin/promo-codes/{off}", json={"active": False}, headers=admin_h, timeout=30)
        assert requests.get(f"{API}/my-promo", headers=h2, timeout=30).json() is None
        a2 = _adh(h2, True)
        assert a2["price"] == float(cfg["price_lawyer"]) and not a2.get("promo_code"), a2

    def test_signup_with_invalid_code_ok(self):
        h, uid = _signup("inv", referral="NAOEXISTE123")
        assert not MONGO.users.find_one({"user_id": uid}).get("promo_code")
