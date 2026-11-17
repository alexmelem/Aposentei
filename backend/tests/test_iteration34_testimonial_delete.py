# Iteration 34: client withdraws own testimonial (DELETE /api/testimonial), admin moderation regression, landing styling
import os
import uuid
import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL")).rstrip("/")
API = f"{BASE_URL}/api"
ADMIN = {"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}
MONGO = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
MARK = f"TEST_iter34_{uuid.uuid4().hex[:6]}"
TEXT = f"{MARK} consegui minha aposentadoria sem sair de casa, recomendo muito!"


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def admin_tok():
    r = requests.post(f"{API}/auth/login", json=ADMIN)
    assert r.status_code == 200, r.text
    return r.json()["session_token"]


def _mk_client(admin_tok, deferido=True):
    email = f"test_dep34_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_Dep34 Cliente Souza"})
    assert r.status_code == 200, r.text
    d = r.json()
    uid = d["user"]["user_id"]
    MONGO.users.update_one({"user_id": uid}, {"$set": {"cidade": "Ananindeua", "uf": "PA"}})
    if deferido:
        c = requests.post(f"{API}/admin/clients/{uid}/case-update", headers=_h(admin_tok), json={"status": "deferido", "text": ""})
        assert c.status_code == 200, c.text
    return {"tok": d["session_token"], "uid": uid}


def _cleanup(uid):
    for c in ("testimonials", "cases", "notifications", "user_sessions", "referrals"):
        MONGO[c].delete_many({"user_id": uid})
    MONGO.users.delete_one({"user_id": uid})


@pytest.fixture(scope="module")
def client(admin_tok):
    c = _mk_client(admin_tok)
    yield c
    _cleanup(c["uid"])


# --- DELETE /api/testimonial
class TestDeleteTestimonial:
    def test_delete_unauth(self):
        r = requests.delete(f"{API}/testimonial")
        assert r.status_code == 401

    def test_delete_without_testimonial_is_ok(self, client):
        r = requests.delete(f"{API}/testimonial", headers=_h(client["tok"]))
        assert r.status_code == 200 and r.json() == {"ok": True}

    def test_submit_approve_landing_then_delete(self, client, admin_tok):
        r = requests.post(f"{API}/testimonial", headers=_h(client["tok"]), json={"rating": 4, "text": TEXT, "consent": True})
        assert r.status_code == 200 and r.json()["status"] == "pendente"
        g = requests.get(f"{API}/testimonial", headers=_h(client["tok"])).json()
        assert g["eligible"] is True and g["testimonial"]["status"] == "pendente" and g["testimonial"]["text"] == TEXT
        tid = g["testimonial"]["testimonial_id"]
        a = requests.post(f"{API}/admin/testimonials/{tid}/status", headers=_h(admin_tok), json={"status": "aprovado"})
        assert a.status_code == 200
        html = requests.get(f"{API}/conheca").text
        assert MARK in html and "TEST_Dep34 Cliente Souza" in html and "Ananindeua/PA" in html
        # client withdraws
        d = requests.delete(f"{API}/testimonial", headers=_h(client["tok"]))
        assert d.status_code == 200 and d.json()["ok"] is True
        g2 = requests.get(f"{API}/testimonial", headers=_h(client["tok"])).json()
        assert g2["testimonial"] is None and g2["eligible"] is True
        assert MONGO.testimonials.count_documents({"user_id": client["uid"]}) == 0
        assert MARK not in requests.get(f"{API}/conheca").text
        rows = requests.get(f"{API}/admin/testimonials", headers=_h(admin_tok)).json()
        assert not any(x.get("testimonial_id") == tid for x in rows)
        # admin status on a withdrawn testimonial -> 404
        a2 = requests.post(f"{API}/admin/testimonials/{tid}/status", headers=_h(admin_tok), json={"status": "aprovado"})
        assert a2.status_code == 404

    def test_resubmit_after_delete_creates_new_id(self, client):
        r = requests.post(f"{API}/testimonial", headers=_h(client["tok"]), json={"rating": 5, "text": TEXT + " de novo", "consent": True})
        assert r.status_code == 200
        t = requests.get(f"{API}/testimonial", headers=_h(client["tok"])).json()["testimonial"]
        assert t["status"] == "pendente" and t["rating"] == 5 and t["testimonial_id"].startswith("dep_")

    def test_delete_only_affects_own(self, client, admin_tok):
        other = _mk_client(admin_tok)
        try:
            requests.post(f"{API}/testimonial", headers=_h(other["tok"]), json={"rating": 3, "text": TEXT + " outro", "consent": True})
            d = requests.delete(f"{API}/testimonial", headers=_h(other["tok"]))
            assert d.status_code == 200
            assert MONGO.testimonials.count_documents({"user_id": client["uid"]}) == 1
            assert MONGO.testimonials.count_documents({"user_id": other["uid"]}) == 0
        finally:
            _cleanup(other["uid"])


# --- admin moderation regression
class TestAdminModeration:
    def test_reject_then_approve(self, client, admin_tok):
        t = requests.get(f"{API}/testimonial", headers=_h(client["tok"])).json()["testimonial"]
        tid = t["testimonial_id"]
        assert requests.post(f"{API}/admin/testimonials/{tid}/status", headers=_h(admin_tok), json={"status": "recusado"}).status_code == 200
        rows = requests.get(f"{API}/admin/testimonials", headers=_h(admin_tok)).json()
        row = next(x for x in rows if x["testimonial_id"] == tid)
        assert row["status"] == "recusado" and row["status_label"] == "Não publicado"
        assert requests.post(f"{API}/admin/testimonials/{tid}/status", headers=_h(admin_tok), json={"status": "aprovado"}).status_code == 200
        row = next(x for x in requests.get(f"{API}/admin/testimonials", headers=_h(admin_tok)).json() if x["testimonial_id"] == tid)
        assert row["status"] == "aprovado" and row["status_label"] == "Publicado"
        assert requests.get(f"{API}/testimonial", headers=_h(client["tok"])).json()["testimonial"]["status"] == "aprovado"

    def test_invalid_status(self, client, admin_tok):
        t = requests.get(f"{API}/testimonial", headers=_h(client["tok"])).json()["testimonial"]
        r = requests.post(f"{API}/admin/testimonials/{t['testimonial_id']}/status", headers=_h(admin_tok), json={"status": "pendente"})
        assert r.status_code == 400 and r.json()["detail"] == "status_invalido"


# --- landing styling
class TestLanding:
    def test_landing_wa_color_and_mobile_padding(self):
        html = requests.get(f"{API}/conheca?ref=abc123").text
        assert "--wa:#0B7A33" in html
        assert "padding-bottom:64px" in html
        assert "{{" not in html and "ABC123" in html
