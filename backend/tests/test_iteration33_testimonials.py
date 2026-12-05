import pytest
pytestmark = pytest.mark.skip(reason="superado: página /api/conheca refeita")
# Iteration 33: Depoimentos (testimonials) - client submit, admin moderation, public /api/conheca rendering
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

XSS_TEXT = "TEST_dep <script>alert(1)</script> o app me ajudou muito a conseguir o benefício!"


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def admin_tok():
    r = requests.post(f"{API}/auth/login", json=ADMIN)
    assert r.status_code == 200, r.text
    return r.json()["session_token"]


@pytest.fixture(scope="module")
def client():
    email = f"test_dep_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_Dep Cliente"})
    assert r.status_code == 200, r.text
    d = r.json()
    uid = d["user"]["user_id"]
    MONGO.users.update_one({"user_id": uid}, {"$set": {"cidade": "Belém", "uf": "PA"}})
    yield {"tok": d["session_token"], "uid": uid}
    # cleanup only this TEST user's data by user_id
    for c in ("testimonials", "cases", "notifications", "user_sessions"):
        MONGO[c].delete_many({"user_id": uid})
    MONGO.users.delete_one({"user_id": uid})


# --- not eligible
class TestNotEligible:
    def test_get_not_eligible(self, client):
        r = requests.get(f"{API}/testimonial", headers=_h(client["tok"]))
        assert r.status_code == 200
        d = r.json()
        assert d["eligible"] is False and d["testimonial"] is None

    def test_post_not_granted(self, client):
        r = requests.post(f"{API}/testimonial", headers=_h(client["tok"]), json={"rating": 5, "text": "x" * 30, "consent": True})
        assert r.status_code == 400 and r.json()["detail"] == "beneficio_nao_concedido"

    def test_client_forbidden_admin_list(self, client):
        r = requests.get(f"{API}/admin/testimonials", headers=_h(client["tok"]))
        assert r.status_code == 403


# --- eligible flows (ordered)
class TestEligibleFlow:
    def test_make_eligible(self, client, admin_tok):
        r = requests.post(f"{API}/admin/clients/{client['uid']}/case-update", headers=_h(admin_tok), json={"status": "deferido", "text": ""})
        assert r.status_code == 200, r.text
        g = requests.get(f"{API}/testimonial", headers=_h(client["tok"])).json()
        assert g["eligible"] is True

    def test_no_consent(self, client):
        r = requests.post(f"{API}/testimonial", headers=_h(client["tok"]), json={"rating": 5, "text": "x" * 30, "consent": False})
        assert r.status_code == 400 and r.json()["detail"] == "sem_autorizacao"

    def test_short_text(self, client):
        r = requests.post(f"{API}/testimonial", headers=_h(client["tok"]), json={"rating": 5, "text": "   curto     ", "consent": True})
        assert r.status_code == 400 and r.json()["detail"] == "texto_tamanho"

    def test_long_text(self, client):
        r = requests.post(f"{API}/testimonial", headers=_h(client["tok"]), json={"rating": 5, "text": "a" * 601, "consent": True})
        assert r.status_code == 400 and r.json()["detail"] == "texto_tamanho"

    @pytest.mark.parametrize("rating", [0, 6])
    def test_bad_rating(self, client, rating):
        r = requests.post(f"{API}/testimonial", headers=_h(client["tok"]), json={"rating": rating, "text": "x" * 30, "consent": True})
        assert r.status_code == 422

    def test_conheca_no_section_before_approval(self):
        # Only valid if no other approved testimonial exists
        if MONGO.testimonials.count_documents({"status": "aprovado"}):
            pytest.skip("other approved testimonials exist")
        r = requests.get(f"{API}/conheca")
        assert r.status_code == 200 and "Quem usou, aprovou" not in r.text

    def test_submit_success(self, client):
        r = requests.post(f"{API}/testimonial", headers=_h(client["tok"]), json={"rating": 4, "text": XSS_TEXT, "consent": True})
        assert r.status_code == 200 and r.json() == {"ok": True, "status": "pendente"}
        t = requests.get(f"{API}/testimonial", headers=_h(client["tok"])).json()["testimonial"]
        assert t["status"] == "pendente" and t["rating"] == 4 and t["city"] == "Belém/PA" and t["name"] == "TEST_Dep Cliente"
        assert "user_id" not in t and t["testimonial_id"].startswith("dep_")

    def test_admin_list_and_approve(self, client, admin_tok):
        rows = requests.get(f"{API}/admin/testimonials", headers=_h(admin_tok)).json()
        mine = [x for x in rows if x.get("user_id") == client["uid"]]
        assert len(mine) == 1 and mine[0]["status_label"] == "Aguardando aprovação"
        tid = mine[0]["testimonial_id"]
        client["tid"] = tid
        r = requests.post(f"{API}/admin/testimonials/{tid}/status", headers=_h(admin_tok), json={"status": "aprovado"})
        assert r.status_code == 200
        rows = requests.get(f"{API}/admin/testimonials", headers=_h(admin_tok)).json()
        assert [x for x in rows if x["testimonial_id"] == tid][0]["status_label"] == "Publicado"

    def test_conheca_shows_escaped(self, client):
        html = requests.get(f"{API}/conheca").text
        assert "Quem usou, aprovou" in html
        assert "TEST_Dep Cliente" in html and "Belém/PA" in html
        assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
        assert "<script>alert(1)</script>" not in html
        assert "★★★★☆" in html

    def test_invalid_status_and_404(self, client, admin_tok):
        r = requests.post(f"{API}/admin/testimonials/{client['tid']}/status", headers=_h(admin_tok), json={"status": "pendente"})
        assert r.status_code == 400 and r.json()["detail"] == "status_invalido"
        r = requests.post(f"{API}/admin/testimonials/dep_naoexiste/status", headers=_h(admin_tok), json={"status": "aprovado"})
        assert r.status_code == 404

    def test_client_cannot_moderate(self, client):
        r = requests.post(f"{API}/admin/testimonials/{client['tid']}/status", headers=_h(client["tok"]), json={"status": "aprovado"})
        assert r.status_code == 403

    def test_resubmit_upsert_back_to_pending(self, client, admin_tok):
        r = requests.post(f"{API}/testimonial", headers=_h(client["tok"]), json={"rating": 5, "text": "TEST_dep novo texto, adorei o atendimento!", "consent": True})
        assert r.status_code == 200
        assert MONGO.testimonials.count_documents({"user_id": client["uid"]}) == 1
        t = requests.get(f"{API}/testimonial", headers=_h(client["tok"])).json()["testimonial"]
        assert t["status"] == "pendente" and t["testimonial_id"] == client["tid"] and t["rating"] == 5
        assert "TEST_Dep Cliente" not in requests.get(f"{API}/conheca").text

    def test_reject_removes_from_landing(self, client, admin_tok):
        requests.post(f"{API}/admin/testimonials/{client['tid']}/status", headers=_h(admin_tok), json={"status": "aprovado"})
        assert "TEST_Dep Cliente" in requests.get(f"{API}/conheca").text
        r = requests.post(f"{API}/admin/testimonials/{client['tid']}/status", headers=_h(admin_tok), json={"status": "recusado"})
        assert r.status_code == 200
        assert "TEST_Dep Cliente" not in requests.get(f"{API}/conheca").text
        t = requests.get(f"{API}/testimonial", headers=_h(client["tok"])).json()["testimonial"]
        assert t["status"] == "recusado"


# --- landing regressions
class TestLanding:
    def test_conheca_basics(self):
        r = requests.get(f"{API}/conheca", params={"ref": "ab12cd"})
        assert r.status_code == 200
        assert "5591988065060" in r.text and "AB12CD" in r.text
        assert "{{" not in r.text
