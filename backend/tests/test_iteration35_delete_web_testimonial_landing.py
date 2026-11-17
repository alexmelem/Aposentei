# Iteration 35: web account deletion (/api/excluir-conta), testimonial web link (/api/depoimento), landing /api/conheca store badges + gallery, app /account/delete regression
import os, re, sys, time, uuid, asyncio
import jwt, pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
BASE_URL = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL")).rstrip("/")
API = f"{BASE_URL}/api"
SECRET = os.environ["JWT_SECRET"]
M = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ADMIN = {"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}
CREATED = []


def _signup(prefix="test_it35"):
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_IT35 Cliente Silva"})
    assert r.status_code == 200, r.text
    d = r.json(); uid = d["user"]["user_id"]; CREATED.append(uid)
    return email, uid, d.get("session_token") or d.get("token")


def _tok(uid, purpose="testimonial", exp=3600):
    return jwt.encode({"sub": uid, "purpose": purpose, "exp": int(time.time()) + exp}, SECRET, algorithm="HS256")


@pytest.fixture(scope="module")
def admin_token():
    r = requests.post(f"{API}/auth/login", json=ADMIN)
    if r.status_code != 200:
        pytest.skip("admin login failed")
    return r.json()["session_token"]


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for uid in CREATED:
        for c in ("testimonials", "cases", "notifications", "user_sessions", "referrals", "deletion_requests", "audit_log", "gov_credentials", "triages"):
            M[c].delete_many({"user_id": uid})
        M.users.delete_one({"user_id": uid})


# ---- Web account deletion
class TestDeleteWeb:
    def test_get_page(self):
        r = requests.get(f"{API}/excluir-conta")
        assert r.status_code == 200 and "text/html" in r.headers["content-type"]
        assert "Excluir minha conta" in r.text and "name='confirm'" in r.text and "{{" not in r.text

    def test_no_confirm(self):
        r = requests.post(f"{API}/excluir-conta", data={"email": "x@example.com", "password": "a"})
        assert r.status_code == 200 and "Marque a confirma" in r.text

    def test_wrong_password(self):
        email, uid, _ = _signup()
        r = requests.post(f"{API}/excluir-conta", data={"email": email, "password": "errada", "confirm": "1"})
        assert "E-mail ou senha incorretos." in r.text
        assert M.users.find_one({"user_id": uid}).get("deletion_requested_at") is None

    def test_correct_password_deletes(self):
        email, uid, tok = _signup()
        r = requests.post(f"{API}/excluir-conta", data={"email": email.upper(), "password": "teste123", "confirm": "1"})
        assert "Pedido recebido" in r.text
        assert M.users.find_one({"user_id": uid}).get("deletion_requested_at") is not None
        assert requests.post(f"{API}/auth/login", json={"email": email, "password": "teste123"}).status_code == 401
        assert requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401
        assert M.audit_log.find_one({"user_id": uid, "action": "account_deletion_requested", "via": "web"})

    def test_admin_never_deleted(self):
        r = requests.post(f"{API}/excluir-conta", data={"email": ADMIN["email"], "password": ADMIN["password"], "confirm": "1"})
        assert "E-mail ou senha incorretos." in r.text
        assert M.users.find_one({"email": ADMIN["email"]}).get("deletion_requested_at") is None
        r = requests.post(f"{API}/excluir-conta", data={"email": ADMIN["email"], "confirm": "1"})
        assert "Pedido recebido" in r.text
        assert requests.post(f"{API}/auth/login", json=ADMIN).status_code == 200

    def test_no_password_generic_and_logged(self):
        email, uid, _ = _signup()
        r = requests.post(f"{API}/excluir-conta", data={"email": email, "confirm": "1"})
        assert "Se existir uma conta" in r.text
        assert M.deletion_requests.find_one({"user_id": uid, "status": "confirmar_por_email"})
        assert M.users.find_one({"user_id": uid}).get("deletion_requested_at") is None
        n0 = M.deletion_requests.count_documents({})
        r = requests.post(f"{API}/excluir-conta", data={"email": f"naoexiste_{uuid.uuid4().hex[:6]}@example.com", "confirm": "1"})
        assert "Se existir uma conta" in r.text and M.deletion_requests.count_documents({}) == n0


# ---- Testimonial via e-mail link
class TestTestimonialWeb:
    def test_invalid_token(self):
        assert "Link expirado" in requests.get(f"{API}/depoimento", params={"t": "abc"}).text
        assert "Link expirado" in requests.get(f"{API}/depoimento").text

    def test_session_jwt_rejected(self):
        email, uid, tok = _signup()
        assert "Link expirado" in requests.get(f"{API}/depoimento", params={"t": tok}).text
        assert "Link expirado" in requests.get(f"{API}/depoimento", params={"t": _tok(uid, purpose="session")}).text
        assert "Link expirado" in requests.get(f"{API}/depoimento", params={"t": _tok(uid, exp=-10)}).text

    def test_not_granted(self):
        email, uid, _ = _signup()
        assert "Ainda não disponível" in requests.get(f"{API}/depoimento", params={"t": _tok(uid)}).text

    def test_full_flow(self, admin_token):
        email, uid, _ = _signup()
        h = {"Authorization": f"Bearer {admin_token}"}
        assert requests.post(f"{API}/admin/clients/{uid}/case-update", headers=h, json={"status": "deferido", "text": ""}).status_code == 200
        t = _tok(uid)
        r = requests.get(f"{API}/depoimento", params={"t": t})
        assert "name='rating'" in r.text and "<textarea" in r.text and "name='consent'" in r.text
        r = requests.post(f"{API}/depoimento", data={"t": t, "rating": "4", "text": "TEST_ texto bem longo de depoimento aqui"})
        assert "Marque a autoriza" in r.text
        r = requests.post(f"{API}/depoimento", data={"t": t, "rating": "4", "text": "curto", "consent": "1"})
        assert "pelo menos 20" in r.text
        r = requests.post(f"{API}/depoimento", data={"t": t, "rating": "4", "text": "TEST_ texto bem longo de depoimento aqui", "consent": "1"})
        assert "Obrigado" in r.text
        lst = requests.get(f"{API}/admin/testimonials", headers=h).json()
        items = lst if isinstance(lst, list) else lst.get("items") or lst.get("testimonials") or []
        mine = [x for x in items if x.get("user_id") == uid]
        assert mine and mine[0]["status"] == "pendente" and mine[0]["rating"] == 4
        r = requests.post(f"{API}/depoimento", data={"t": _tok(uid, purpose="x"), "rating": "5", "text": "TEST_ texto bem longo de depoimento aqui", "consent": "1"})
        assert "Link expirado" in r.text


def _run_case_update_capture(uid):
    sys.path.insert(0, "/app/backend")
    import server
    sent = []

    async def fake(**kw):
        server._assert_safe_email(kw["subject"], kw["html"]); sent.append(kw); return "x"

    async def go():
        server.send_email = fake
        server.PUBLIC_BASE["url"] = BASE_URL
        await server.admin_case_update(uid, server.CaseUpdateIn(status="deferido", text=""), admin={"email": "test@x", "user_id": "t", "role": "admin"})
    asyncio.run(go())
    return sent


# ---- Approval e-mail contains testimonial button (in-process, send_email captured)
class TestApprovalEmail:
    def test_email_has_button_and_valid_token(self):
        email, uid, _ = _signup()
        sent = _run_case_update_capture(uid)
        mail = [s for s in sent if s["to"] == email]
        assert mail, sent
        html = mail[0]["html"]
        assert "Deixar meu depoimento" in html
        m = re.search(r"/api/depoimento\?t=([A-Za-z0-9_.\-]+)", html)
        assert m
        p = jwt.decode(m.group(1), SECRET, algorithms=["HS256"])
        assert p["sub"] == uid and p["purpose"] == "testimonial"
        assert "name='rating'" in requests.get(f"{API}/depoimento", params={"t": m.group(1)}).text


# ---- Landing
class TestLanding:
    def test_conheca(self):
        r = requests.get(f"{API}/conheca")
        assert r.status_code == 200
        h = r.text
        assert "Google Play" in h and "App Store" in h and "Fazer minha análise grátis" in h
        assert "App disponível" in h and ("id='fotos'" in h or 'id="fotos"' in h)
        assert "Veja o app por dentro" in h and "excluir-conta" in h
        assert not re.search(r"\{\{[A-Z_]+\}\}", h)
        for n in ("analise", "inicio", "documentos", "andamento", "financeiro"):
            assert f"/api/landing-img/{n}.jpg" in h
            ri = requests.get(f"{API}/landing-img/{n}.jpg")
            assert ri.status_code == 200 and ri.headers["content-type"] == "image/jpeg" and len(ri.content) > 5000

    def test_img_invalid(self):
        for bad in ("nope.jpg", "..%2Fserver.py", "ANALISE.jpg", "analise.png", "..%2F..%2Fetc%2Fpasswd"):
            assert requests.get(f"{API}/landing-img/{bad}").status_code == 404, bad

    def test_privacidade_link(self):
        assert "excluir-conta" in requests.get(f"{API}/privacidade").text


# ---- Regression: app deletion
class TestAppDelete:
    def test_account_delete(self):
        email, uid, tok = _signup()
        h = {"Authorization": f"Bearer {tok}"}
        assert requests.post(f"{API}/account/delete", headers=h, json={"confirm": False}).status_code == 400
        assert requests.post(f"{API}/account/delete", headers=h, json={"confirm": True}).status_code == 200
        assert requests.get(f"{API}/auth/me", headers=h).status_code == 401
        assert M.revoked_tokens.find_one({"token": tok})
        assert requests.post(f"{API}/auth/login", json={"email": email, "password": "teste123"}).status_code == 401
