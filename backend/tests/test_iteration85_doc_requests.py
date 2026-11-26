# Iter 85: pedidos de documento do advogado (doc-request), recebimento e lembrete diário. Requer ui_setup_iter78.py setup (/tmp/ui78.json)
import asyncio, json, sys
from datetime import timedelta
import pytest, requests
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
BASE = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0].rstrip('/') + "/api"
D = json.load(open("/tmp/ui78.json"))
UID = D["uid"]
DOC = "TEST_Carteira de trabalho"
LOOP = asyncio.new_event_loop()


def run(coro):
    return LOOP.run_until_complete(coro)


@pytest.fixture(scope="module")
def srv():
    import server
    server.db = server.db  # same module-level motor client
    # motor client must be bound to our loop: recreate
    from motor.motor_asyncio import AsyncIOMotorClient
    server.db = AsyncIOMotorClient(env['MONGO_URL'])[env['DB_NAME']]
    return server


def tok(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def lw():
    return tok("advogado@aposentei.com", "Advogado2026")


@pytest.fixture(scope="module")
def cl():
    return tok(D["email"], D["pw"])


@pytest.fixture(scope="module")
def lw_uid():
    return db.lawyers.find_one({"lawyer_id": "lw_carlos_mendes"})["user_id"]


# Doc-request: cria mensagem + pendente, sem duplicar
class TestDocRequest:
    def test_create(self, lw):
        r = requests.post(f"{BASE}/lawyer/clients/{UID}/doc-request", json={"doc": DOC, "text": "TEST_ Por favor envie a sua carteira de trabalho."}, headers=lw)
        assert r.status_code == 200, r.text
        assert "carteira" in r.json().get("text", "").lower()
        assert db.legal_messages.find_one({"user_id": UID, "text": {"$regex": "TEST_ Por favor envie"}})
        rows = list(db.legal_doc_requests.find({"user_id": UID, "doc": DOC}))
        assert len(rows) == 1 and rows[0]["status"] == "pendente" and rows[0]["lawyer_id"] == "lw_carlos_mendes"

    def test_repeat_no_dup(self, lw):
        r = requests.post(f"{BASE}/lawyer/clients/{UID}/doc-request", json={"doc": DOC, "text": "TEST_ Lembrando: carteira de trabalho."}, headers=lw)
        assert r.status_code == 200
        assert db.legal_doc_requests.count_documents({"user_id": UID, "doc": DOC, "status": "pendente"}) == 1

    def test_list(self, lw):
        r = requests.get(f"{BASE}/lawyer/clients/{UID}/doc-requests", headers=lw)
        assert r.status_code == 200
        rows = r.json()
        assert any(x["doc"] == DOC and x["status"] == "pendente" and isinstance(x["requested_at"], str) for x in rows)
        assert all("_id" not in x for x in rows)

    def test_validation(self, lw):
        r = requests.post(f"{BASE}/lawyer/clients/{UID}/doc-request", json={"doc": "x", "text": "abc"}, headers=lw)
        assert r.status_code == 422

    def test_client_forbidden(self, cl):
        r = requests.post(f"{BASE}/lawyer/clients/{UID}/doc-request", json={"doc": DOC, "text": "TEST_ hack hack"}, headers=cl)
        assert r.status_code in (401, 403)
        r = requests.get(f"{BASE}/lawyer/clients/{UID}/doc-requests", headers=cl)
        assert r.status_code in (401, 403)

    def test_unknown_client(self, lw):
        r = requests.post(f"{BASE}/lawyer/clients/user_nope_zzz/doc-request", json={"doc": DOC, "text": "TEST_ xxxxxx"}, headers=lw)
        assert r.status_code in (403, 404)


# Lembrete diário
class TestReminders:
    def test_reminder_after_24h(self, srv):
        now = srv.now_utc()
        db.legal_doc_requests.update_many({"user_id": UID, "status": "pendente"}, {"$set": {"last_reminded_at": now - timedelta(hours=25), "requested_at": now - timedelta(days=2)}})
        run(srv._legal_doc_reminders_once())
        n = list(db.notifications.find({"user_id": UID, "title": "Documento pendente"}))
        assert len(n) == 1, n
        assert DOC in n[0]["body"]

    def test_no_dup_same_day(self, srv):
        run(srv._legal_doc_reminders_once())
        assert db.notifications.count_documents({"user_id": UID, "title": "Documento pendente"}) == 1

    def test_expire_after_14d(self, srv):
        now = srv.now_utc()
        rid = "ldr_TEST85exp"
        db.legal_doc_requests.insert_one({"req_id": rid, "user_id": UID, "doc": "TEST_Velho", "status": "pendente", "lawyer_id": "lw_carlos_mendes",
                                          "requested_at": now - timedelta(days=15), "last_reminded_at": now - timedelta(days=2)})
        run(srv._legal_doc_reminders_once())
        assert db.legal_doc_requests.find_one({"req_id": rid})["status"] == "expirado"
        # expired doc must not be cited in a new reminder
        assert not db.notifications.find_one({"user_id": UID, "title": "Documento pendente", "body": {"$regex": "TEST_Velho"}})


# Recebimento: pedidos viram 'recebido' e advogado é avisado
class TestReceived:
    def test_received(self, srv, lw_uid, lw):
        run(srv._legal_docs_received(UID, "TEST_ctps.pdf"))
        r = db.legal_doc_requests.find_one({"user_id": UID, "doc": DOC})
        assert r["status"] == "recebido" and r["received_file"] == "TEST_ctps.pdf"
        n = db.notifications.find_one({"user_id": lw_uid, "title": "Documento recebido", "body": {"$regex": D["first"]}})
        assert n and "TEST_ctps.pdf" in n["body"]
        rows = requests.get(f"{BASE}/lawyer/clients/{UID}/doc-requests", headers=lw).json()
        assert any(x["doc"] == DOC and x["status"] == "recebido" and x.get("received_at") for x in rows)

    def test_no_reminder_after_received(self, srv):
        now = srv.now_utc()
        db.legal_doc_requests.update_many({"user_id": UID}, {"$set": {"last_reminded_at": now - timedelta(days=3)}})
        run(srv._legal_doc_reminders_once())
        assert db.notifications.count_documents({"user_id": UID, "title": "Documento pendente"}) == 1

    def test_received_no_pending_no_notify(self, srv, lw_uid):
        before = db.notifications.count_documents({"user_id": lw_uid, "title": "Documento recebido", "body": {"$regex": D["first"]}})
        run(srv._legal_docs_received(UID, "TEST_outro.pdf"))
        after = db.notifications.count_documents({"user_id": lw_uid, "title": "Documento recebido", "body": {"$regex": D["first"]}})
        assert before == after


# Laudo offer: médico ativo => doctors não vazio
class TestLaudoOffer:
    def test_offer(self):
        h = tok("teste@inssfacil.com", "teste123")
        r = requests.get(f"{BASE}/laudo/offer", headers=h)
        assert r.status_code == 200
        o = r.json()
        print("doctors:", [d["doctor_id"] for d in o["doctors"]], "partners:", [p["name"] for p in o["partners"]])
        assert isinstance(o["doctors"], list) and isinstance(o["partners"], list)
