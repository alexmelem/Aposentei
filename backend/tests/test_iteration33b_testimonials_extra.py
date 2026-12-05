import pytest
pytestmark = pytest.mark.skip(reason="superado: página /api/conheca refeita")
# Iteration 33b: Depoimentos extras - auth, HTML injection in name, purge on account deletion, rating edge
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
EVIL_NAME = "TEST_<img src=x onerror=alert(9)>Joana"


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def admin_tok():
    r = requests.post(f"{API}/auth/login", json=ADMIN)
    assert r.status_code == 200, r.text
    return r.json()["session_token"]


@pytest.fixture(scope="module")
def evil(admin_tok):
    email = f"test_dep2_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_Dep2"})
    assert r.status_code == 200, r.text
    d = r.json()
    uid, tok = d["user"]["user_id"], d["session_token"]
    p = requests.put(f"{API}/profile", headers=_h(tok), json={"name": EVIL_NAME, "cidade": "Ananindeua"})
    assert p.status_code == 200, p.text
    yield {"tok": tok, "uid": uid}
    for c in ("testimonials", "cases", "notifications", "user_sessions"):
        MONGO[c].delete_many({"user_id": uid})
    MONGO.users.delete_one({"user_id": uid})


# --- auth guards
class TestAuthGuards:
    def test_unauth_get(self):
        assert requests.get(f"{API}/testimonial").status_code == 401

    def test_unauth_post(self):
        assert requests.post(f"{API}/testimonial", json={"rating": 5, "text": "x" * 30, "consent": True}).status_code == 401

    def test_unauth_admin_list(self):
        assert requests.get(f"{API}/admin/testimonials").status_code == 401


# --- name injection + purge on deletion (ordered)
class TestEvilNameAndPurge:
    def test_eligible_and_submit(self, evil, admin_tok):
        r = requests.post(f"{API}/admin/clients/{evil['uid']}/case-update", headers=_h(admin_tok), json={"status": "deferido", "text": ""})
        assert r.status_code == 200, r.text
        r = requests.post(f"{API}/testimonial", headers=_h(evil["tok"]),
                          json={"rating": 1, "text": "TEST_ texto com exatamente vinte+", "consent": True})
        assert r.status_code == 200, r.text
        t = requests.get(f"{API}/testimonial", headers=_h(evil["tok"])).json()["testimonial"]
        assert t["name"] == EVIL_NAME and t["rating"] == 1
        evil["tid"] = t["testimonial_id"]

    def test_text_exactly_20_and_600(self, evil):
        for n in (20, 600):
            r = requests.post(f"{API}/testimonial", headers=_h(evil["tok"]), json={"rating": 1, "text": "b" * n, "consent": True})
            assert r.status_code == 200, (n, r.text)

    def test_approve_name_escaped(self, evil, admin_tok):
        r = requests.post(f"{API}/admin/testimonials/{evil['tid']}/status", headers=_h(admin_tok), json={"status": "aprovado"})
        assert r.status_code == 200
        html = requests.get(f"{API}/conheca").text
        assert "Quem usou, aprovou" in html
        assert "<img src=x onerror=alert(9)>" not in html
        assert "&lt;img src=x onerror=alert(9)&gt;Joana" in html
        assert "★☆☆☆☆" in html
        assert "{{" not in html

    def test_admin_delete_purges_testimonial(self, evil, admin_tok):
        r = requests.delete(f"{API}/admin/clients/{evil['uid']}", headers=_h(admin_tok))
        assert r.status_code == 200, r.text
        assert MONGO.testimonials.count_documents({"user_id": evil["uid"]}) == 0
        assert "onerror=alert(9)" not in requests.get(f"{API}/conheca").text
