# Iteration 67: retest of promo-code fixes — contract retro % (guiado), /plan-options with promo, body-code fallback, upgrade price_before_promo.
import io
import os
import re
import uuid

import pytest
import requests
from pymongo import MongoClient
from pypdf import PdfReader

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
    email = f"TEST_it67_{tag}_{uuid.uuid4().hex[:6]}@exemplo.com"
    body = {"email": email, "password": "teste123", "name": f"TEST Iter67 {tag}", "phone": "(91) 98806-5060"}
    if referral:
        body["referral_code"] = referral
    r = requests.post(f"{API}/auth/signup", json=body, timeout=30)
    assert r.status_code == 200, r.text
    CREATED_USERS.append(r.json()["user"]["user_id"])
    return {"Authorization": "Bearer " + r.json()["session_token"]}, r.json()["user"]["user_id"]


def _mkcode(admin_h, tag, pct):
    c = f"TESTQ{tag}{uuid.uuid4().hex[:6].upper()}"[:20]
    r = requests.post(f"{API}/admin/promo-codes", json={"code": c, "pct": pct}, headers=admin_h, timeout=30)
    assert r.status_code == 200, r.text
    CREATED_CODES.append(c)
    return c


def _adh(h, with_lawyer, promo=None):
    body = {"with_lawyer": with_lawyer, "accepted": True, "authorize_discount": True}
    if promo is not None:
        body["promo_code"] = promo
    r = requests.post(f"{API}/adhesion", json=body, headers=h, timeout=90)
    assert r.status_code == 200, r.text
    return r.json()


def _contract_pcts(admin_h, uid):
    docs = list(MONGO.documents.find({"user_id": uid, "generated": True}, {"_id": 0, "doc_id": 1, "kind": 1}))
    assert docs, "no generated legal docs"
    found = {}
    for d in docs:
        r = requests.get(f"{API}/admin/files/{d['doc_id']}", headers=admin_h, timeout=60)
        assert r.status_code == 200, (d, r.status_code, r.text[:200])
        text = " ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r.content)).pages)
        text = re.sub(r"\s+", " ", text)
        found[d["kind"]] = sorted(set(re.findall(r"(\d+(?:[.,]\d+)?)\s*% \(por cento\)", text)))
    return found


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


# ---- 1) Contract text uses discounted retro % (guiado and jurídico)
class TestContractRetro:
    def test_guiado_contract_shows_discounted_retro(self, admin_h, cfg):
        c = _mkcode(admin_h, "C", 20)
        h, uid = _signup("cg", referral=c)
        a = _adh(h, False)
        exp = round(float(cfg.get("retro_pct_self", 10)) * 0.8, 2)
        assert a["retro_pct"] == exp, a
        r = requests.post(f"{API}/legal-docs/generate", headers=h, timeout=90)
        assert r.status_code == 200, r.text
        pcts = _contract_pcts(admin_h, uid)
        print("guiado pcts", pcts)
        allp = {x for v in pcts.values() for x in v}
        assert f"{exp:g}" in allp, pcts
        assert f"{float(cfg.get('retro_pct_self', 10)):g}" not in allp, pcts

    def test_juridico_contract_shows_discounted_retro(self, admin_h, cfg):
        c = _mkcode(admin_h, "J", 20)
        h, uid = _signup("cj", referral=c)
        a = _adh(h, True)
        exp = round(float(cfg.get("retro_pct", 20)) * 0.8, 2)
        assert a["retro_pct"] == exp
        pcts = _contract_pcts(admin_h, uid)  # generated automatically on adhesion
        print("juridico pcts", pcts)
        allp = {x for v in pcts.values() for x in v}
        assert f"{exp:g}" in allp, pcts
        assert f"{float(cfg.get('retro_pct', 20)):g}" not in allp, pcts


# ---- 2) /plan-options with promo param and with signup code
class TestPlanOptions:
    def test_plan_options_promo_param(self, admin_h, cfg):
        c = _mkcode(admin_h, "P", 20)
        h, _ = _signup("po")
        base = requests.get(f"{API}/plan-options", headers=h, timeout=30).json()
        assert "promo" not in base
        d = requests.get(f"{API}/plan-options", params={"promo": c.lower()}, headers=h, timeout=30).json()
        print(d)
        assert d["promo"]["code"] == c and d["promo"]["pct"] == 20
        assert d["promo"]["retro_pct"] == round(float(cfg.get("retro_pct", 20)) * 0.8, 2)
        assert d["promo"]["retro_pct_self"] == round(float(cfg.get("retro_pct_self", 10)) * 0.8, 2)
        for k in ("app", "lawyer"):
            assert d["options"][k]["total"] == round(base["options"][k]["total"] * 0.8, 2), (k, d, base)
        inv = requests.get(f"{API}/plan-options", params={"promo": "NAOEXISTE999"}, headers=h, timeout=30).json()
        assert "promo" not in inv and inv["options"]["app"]["total"] == base["options"]["app"]["total"]

    def test_plan_options_signup_code_and_upgrade_label(self, admin_h, cfg):
        c = _mkcode(admin_h, "S", 20)
        h, _ = _signup("ps", referral=c)
        d = requests.get(f"{API}/plan-options", headers=h, timeout=30).json()
        assert d.get("promo", {}).get("code") == c, d
        _adh(h, False)
        d2 = requests.get(f"{API}/plan-options", headers=h, timeout=30).json()
        extra = round(float(cfg["price_upgrade"]) * 0.8, 2)
        print("upgrade", d2.get("upgrade"))
        assert d2["upgrade"]["extra"] == extra, d2
        n = d2["upgrade"]["n"]
        val = f"{extra / n:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        assert val in d2["upgrade"]["label"], d2["upgrade"]


# ---- 3) invalid body code falls back to signup code
class TestFallback:
    def test_invalid_body_code_uses_signup_code(self, admin_h, cfg):
        c = _mkcode(admin_h, "F", 20)
        h, _ = _signup("fb", referral=c)
        a = _adh(h, True, promo="NAOEXISTE999")
        assert a.get("promo_code") == c and a["price"] == round(float(cfg["price_lawyer"]) * 0.8, 2), a


# ---- 5) upgrade price_before_promo = full base (no discount)
class TestUpgradeBase:
    def test_upgrade_price_before_promo(self, admin_h, cfg):
        c = _mkcode(admin_h, "U", 20)
        h, uid = _signup("up", referral=c)
        g = _adh(h, False)
        gdb = MONGO.adhesions.find_one({"adhesion_id": g["adhesion_id"]})
        assert gdb["price_before_promo"] == float(cfg["price_self"]), gdb
        up = _adh(h, True)
        udb = MONGO.adhesions.find_one({"adhesion_id": up["adhesion_id"]})
        print("upgrade doc", {k: udb.get(k) for k in ("price", "price_before_promo", "upgrade_extra", "promo_pct", "retro_pct")})
        assert udb["price_before_promo"] == round(float(cfg["price_self"]) + float(cfg["price_upgrade"]), 2)
        assert udb["price"] == round((float(cfg["price_self"]) + float(cfg["price_upgrade"])) * 0.8, 2)
        assert udb["retro_pct"] == round(float(cfg.get("retro_pct", 20)) * 0.8, 2)
