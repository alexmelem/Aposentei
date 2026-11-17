# Iteration 31: Apoio Jurídico 10% do retroativo (contrato cláusula 5, /conheca, POST /admin/clients/{id}/retroativo, retro_pct config)
# + exportar planilha de tarefas (export-link de uso único + tasks.csv)
import io, os, sys, uuid, asyncio, requests, pytest
from unittest import mock
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ASAAS_ON = bool(os.environ.get("ASAAS_API_KEY"))


def _login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def _signup(tag):
    email = f"test_iter31_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Teste123!", "name": f"TEST_Iter31 {tag}"}).json()
    return {"uid": d["user"]["user_id"], "h": {"Authorization": f"Bearer {d['session_token']}"}, "email": email}


@pytest.fixture(scope="module")
def admin_h():
    return _login("equipe@inssfacil.com", "EquipeINSS2026")


@pytest.fixture(scope="module")
def users():
    law, app_ = _signup("law"), _signup("app")
    for u, wl in ((law, True), (app_, False)):
        r = requests.post(f"{API}/adhesion", headers=u["h"], json={"with_lawyer": wl, "accepted": True, "authorize_discount": True})
        assert r.status_code == 200, r.text
    noadh = _signup("noadh")
    yield {"law": law, "app": app_, "noadh": noadh}
    at = _login("alexmelem@hotmail.com", "Melem2003!")
    for u in (law, app_, noadh):
        DB.notifications.delete_many({"user_id": u["uid"]})
        requests.delete(f"{API}/admin/clients/{u['uid']}", headers=at)


def _pdf_text(h, doc_id):
    from pypdf import PdfReader
    b = requests.get(f"{API}/files/{doc_id}", headers=h).content
    return " ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(b)).pages).replace("\n", " ")


# --- Contrato: cláusula 5 só com Apoio Jurídico
class TestContract:
    def test_contract_with_lawyer_has_retro(self, users):
        u = users["law"]
        r = requests.post(f"{API}/legal-docs/generate", headers=u["h"], timeout=90)
        assert r.status_code == 200, r.text
        docs = {d["kind"]: d["doc_id"] for d in r.json()["documents"]}
        c = _pdf_text(u["h"], docs["contrato_adesao"])
        low = c.lower()
        assert "10%" in c and "retroativo" in low and "rpv" in low and "precatório" in low, c[:2000]

    def test_contract_without_lawyer_no_retro(self, users):
        u = users["app"]
        r = requests.post(f"{API}/legal-docs/generate", headers=u["h"], timeout=90)
        assert r.status_code == 200, r.text
        docs = {d["kind"]: d["doc_id"] for d in r.json()["documents"]}
        c = _pdf_text(u["h"], docs["contrato_adesao"])
        assert "retroativo" not in c.lower() and "rpv" not in c.lower()


# --- Landing /conheca
def test_conheca_retro_note():
    r = requests.get(f"{API}/conheca")
    assert r.status_code == 200
    assert "10% sobre o valor retroativo" in r.text


# --- POST /admin/clients/{id}/retroativo
class TestRetro:
    def test_client_forbidden(self, users):
        r = requests.post(f"{API}/admin/clients/{users['law']['uid']}/retroativo", headers=users["law"]["h"], json={"valor": 1000})
        assert r.status_code == 403

    @pytest.mark.parametrize("v", [0, -5, 10_000_001])
    def test_valor_invalido(self, admin_h, users, v):
        r = requests.post(f"{API}/admin/clients/{users['law']['uid']}/retroativo", headers=admin_h, json={"valor": v})
        assert r.status_code == 400 and r.json()["detail"] == "valor_invalido", r.text

    def test_valor_not_number_422(self, admin_h, users):
        r = requests.post(f"{API}/admin/clients/{users['law']['uid']}/retroativo", headers=admin_h, json={"valor": "abc"})
        assert r.status_code == 422

    def test_sem_apoio_juridico(self, admin_h, users):
        for k in ("app", "noadh"):
            r = requests.post(f"{API}/admin/clients/{users[k]['uid']}/retroativo", headers=admin_h, json={"valor": 1000})
            assert r.status_code == 400 and r.json()["detail"] == "sem_apoio_juridico", r.text

    def test_unknown_user(self, admin_h):
        r = requests.post(f"{API}/admin/clients/nope_{uuid.uuid4().hex[:6]}/retroativo", headers=admin_h, json={"valor": 1000})
        assert r.status_code in (400, 404)

    def test_cpf_obrigatorio_or_success(self, admin_h, users):
        uid = users["law"]["uid"]
        if ASAAS_ON:
            r = requests.post(f"{API}/admin/clients/{uid}/retroativo", headers=admin_h, json={"valor": 1000})
            assert r.status_code == 400 and r.json()["detail"] == "cpf_obrigatorio", r.text
            assert not DB.billings.find_one({"user_id": uid, "payments.kind": "retroativo"})
        else:
            # Asaas off in this env -> demo charge (no real Asaas call)
            r = requests.post(f"{API}/admin/clients/{uid}/retroativo", headers=admin_h, json={"valor": 25000})
            assert r.status_code == 200, r.text
            d = r.json()
            assert d["value"] == 2500.0 and d["payment_id"].startswith("demo_")
            b = DB.billings.find_one({"user_id": uid})
            row = [p for p in b["payments"] if p["kind"] == "retroativo"][0]
            assert row["value"] == 2500.0 and row["retro_base"] == 25000 and row["status"] == "PENDING"
            # 409 second time
            r2 = requests.post(f"{API}/admin/clients/{uid}/retroativo", headers=admin_h, json={"valor": 1000})
            assert r2.status_code == 409 and r2.json()["detail"] == "retroativo_ja_cobrado"

    def test_inprocess_success_and_409_mocked(self, users):
        """Success path in-process with _asaas_on mocked False (no real charge)."""
        sys.path.insert(0, "/app/backend")
        import server
        from motor.motor_asyncio import AsyncIOMotorClient
        uid = users["law"]["uid"]
        admin = DB.users.find_one({"email": "equipe@inssfacil.com"}, {"_id": 0})

        class Req:
            headers = {"host": "x"}
            base_url = "http://x/"
            url = type("U", (), {"scheme": "https", "netloc": "x"})()

        async def run():
            server.db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
            DB.billings.update_one({"user_id": uid}, {"$pull": {"payments": {"kind": "retroativo"}}})
            DB.config.find_one({})  # noqa
            with mock.patch.object(server, "_asaas_on", return_value=False), mock.patch.object(server, "send_email", new=mock.AsyncMock()), \
                    mock.patch.object(server, "_public_base", return_value="https://x"):
                out = await server.admin_bill_retro(uid, server.RetroIn(valor=12345.67), Req(), admin)
                assert out["value"] == round(12345.67 * 0.10, 2) and out["payment_id"].startswith("demo_")
                try:
                    await server.admin_bill_retro(uid, server.RetroIn(valor=100), Req(), admin)
                    assert False, "expected 409"
                except server.HTTPException as e:
                    assert e.status_code == 409 and e.detail == "retroativo_ja_cobrado"
            n = DB.notifications.find_one({"user_id": uid, "title": "Cobrança dos atrasados"})
            assert n is not None
        asyncio.run(run())


# --- Config retro_pct
class TestConfig:
    def test_retro_pct_validation(self, admin_h):
        orig = requests.get(f"{API}/admin/config", headers=admin_h).json()
        assert orig.get("retro_pct") == 10, orig.get("retro_pct")
        r = requests.put(f"{API}/admin/config", headers=admin_h, json={"retro_pct": 50})
        assert r.status_code == 400, r.text
        r = requests.put(f"{API}/admin/config", headers=admin_h, json={"retro_pct": -1})
        assert r.status_code == 400, r.text
        try:
            r = requests.put(f"{API}/admin/config", headers=admin_h, json={"retro_pct": 12})
            assert r.status_code == 200, r.text
            assert requests.get(f"{API}/admin/config", headers=admin_h).json()["retro_pct"] == 12
        finally:
            r = requests.put(f"{API}/admin/config", headers=admin_h, json={"retro_pct": 10})
            assert r.status_code == 200
        assert requests.get(f"{API}/admin/config", headers=admin_h).json()["retro_pct"] == 10


# --- Tasks export
class TestTasksExport:
    def test_export_link_forbidden_for_client(self, users):
        assert requests.post(f"{API}/admin/tasks/export-link", headers=users["law"]["h"]).status_code == 403
        assert requests.post(f"{API}/admin/tasks/export-link").status_code in (401, 403)

    def test_csv_once(self, admin_h):
        r = requests.post(f"{API}/admin/tasks/export-link", headers=admin_h)
        assert r.status_code == 200, r.text
        url = r.json()["url"]
        assert url.startswith("/api/admin/tasks.csv?k=")
        full = API[:-4] + url
        c = requests.get(full)
        assert c.status_code == 200, c.text
        assert "text/csv" in c.headers["content-type"]
        assert "attachment" in c.headers.get("content-disposition", "") and "tarefas_pendentes_" in c.headers["content-disposition"]
        body = c.content.decode("utf-8")
        assert body.startswith("\ufeff")
        lines = body.lstrip("\ufeff").split("\r\n")
        assert lines[0] == "Nº;Tarefa;Cliente;Desde;Detalhe;ID do cliente"
        n_tasks = len(requests.get(f"{API}/admin/tasks", headers=admin_h).json())
        assert len(lines) - 1 == n_tasks, (len(lines), n_tasks)
        if n_tasks:
            assert lines[1].startswith('"1";') and lines[1].count('";"') == 5
        assert requests.get(full).status_code == 403  # reuse

    def test_invalid_key(self):
        assert requests.get(f"{API}/admin/tasks.csv?k=invalid_{uuid.uuid4().hex}").status_code == 403
        assert requests.get(f"{API}/admin/tasks.csv").status_code == 422

    def test_expired_key(self, admin_h):
        from datetime import datetime, timezone, timedelta
        k = f"TEST_{uuid.uuid4().hex}"
        DB.export_links.insert_one({"key": k, "by": "equipe@inssfacil.com", "expires_at": datetime.now(timezone.utc) - timedelta(minutes=1)})
        assert requests.get(f"{API}/admin/tasks.csv?k={k}").status_code == 403
        DB.export_links.delete_many({"key": k})
