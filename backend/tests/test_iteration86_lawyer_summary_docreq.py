# Iter 86: resumo do caso para o advogado (summary) e documento por pedido (req_id no upload do chat jurídico).
# Requer: python tests/ui_setup_iter78.py setup (/tmp/ui78.json). Rodar com -n0. Cleanup: tests/cleanup_iter86.py e depois ui_setup_iter78.py cleanup
import base64, json, time, uuid
from datetime import datetime, timezone
import pytest, requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
BASE = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0].rstrip('/') + "/api"
D = json.load(open("/tmp/ui78.json"))
UID = D["uid"]
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
DA, DB, DC = "TEST_Doc A RG", "TEST_Doc B CTPS", "TEST_Doc C Laudo"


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


def status(doc):
    r = db.legal_doc_requests.find_one({"user_id": UID, "doc": doc})
    return r and r["status"]


def wait_status(doc, want, sec=8):
    for _ in range(sec * 2):
        if status(doc) == want:
            return True
        time.sleep(0.5)
    return status(doc) == want


def upload(cl, req_id=None, name="TEST_iter86.png"):
    data = {"kind": "outros"}
    if req_id is not None:
        data["req_id"] = req_id
    return requests.post(f"{BASE}/legal-chat/me/files", files={"file": (name, PNG, "image/png")}, data=data, headers=cl)


# Summary: dados do caso para o advogado
class TestSummary:
    def test_seed_triage(self):
        db.triages.insert_one({"triage_id": f"tr_TEST86_{uuid.uuid4().hex[:6]}", "user_id": UID, "created_at": datetime.now(timezone.utc), "eligible": True,
                               "ai_result": {"benefit_name": "TEST_Aposentadoria por idade", "explicacao": "TEST_ explicacao do caso", "proximos_passos": ["TEST_p1", "TEST_p2"]}})

    def test_summary_ok(self, lw):
        r = requests.get(f"{BASE}/lawyer/clients/{UID}/summary", headers=lw)
        assert r.status_code == 200, r.text
        s = r.json()
        for k in ("name", "cpf", "benefit", "eligible", "explanation", "next_steps", "documents", "pending"):
            assert k in s, k
        assert s["name"].startswith("TEST78ui") and s["cpf"] == "11144477735"
        assert s["benefit"] == "TEST_Aposentadoria por idade" and s["eligible"] is True
        assert s["explanation"] == "TEST_ explicacao do caso" and s["next_steps"] == ["TEST_p1", "TEST_p2"]
        assert isinstance(s["documents"], list) and isinstance(s["pending"], list)

    def test_summary_client_forbidden(self, cl):
        assert requests.get(f"{BASE}/lawyer/clients/{UID}/summary", headers=cl).status_code in (401, 403)

    def test_summary_other_client_404(self, lw):
        assert requests.get(f"{BASE}/lawyer/clients/user_8d064c01ccbb/summary", headers=lw).status_code in (403, 404)

    def test_summary_no_auth(self):
        assert requests.get(f"{BASE}/lawyer/clients/{UID}/summary").status_code in (401, 403)


# Pedidos: doc_requests no GET do cliente e upload com req_id
class TestDocByRequest:
    def test_create_requests(self, lw):
        for d in (DA, DB):
            r = requests.post(f"{BASE}/lawyer/clients/{UID}/doc-request", json={"doc": d, "text": f"TEST_ Por favor envie {d}"}, headers=lw)
            assert r.status_code == 200, r.text

    def test_client_get_doc_requests(self, cl):
        r = requests.get(f"{BASE}/legal-chat/me", headers=cl)
        assert r.status_code == 200, r.text
        reqs = r.json()["doc_requests"]
        docs = {x["doc"]: x["req_id"] for x in reqs}
        assert DA in docs and DB in docs and all(x["req_id"].startswith("ldr_") for x in reqs)

    def test_lawyer_get_no_doc_requests(self, lw):
        r = requests.get(f"{BASE}/legal-chat/{UID}", headers=lw)
        assert r.status_code == 200 and r.json()["doc_requests"] == []

    def test_summary_pending(self, lw):
        s = requests.get(f"{BASE}/lawyer/clients/{UID}/summary", headers=lw).json()
        assert DA in s["pending"] and DB in s["pending"]

    def test_upload_no_req_with_two_pending_closes_none(self, cl):
        r = upload(cl)
        assert r.status_code == 200, r.text
        time.sleep(3)
        assert status(DA) == "pendente" and status(DB) == "pendente"

    def test_upload_with_req_id_closes_only_that(self, cl):
        rid = db.legal_doc_requests.find_one({"user_id": UID, "doc": DA})["req_id"]
        r = upload(cl, rid, "TEST_iter86_A.png")
        assert r.status_code == 200, r.text
        assert wait_status(DA, "recebido")
        time.sleep(1)
        assert status(DB) == "pendente"
        assert db.legal_doc_requests.find_one({"user_id": UID, "doc": DA})["received_file"] == "TEST_iter86_A.png"

    def test_client_get_after(self, cl):
        reqs = requests.get(f"{BASE}/legal-chat/me", headers=cl).json()["doc_requests"]
        assert [x["doc"] for x in reqs if x["doc"].startswith("TEST_")] == [DB]

    def test_upload_no_req_single_pending_closes(self, cl):
        r = upload(cl, None, "TEST_iter86_B.png")
        assert r.status_code == 200
        assert wait_status(DB, "recebido")

    def test_upload_bad_req_id_closes_none(self, lw, cl):
        requests.post(f"{BASE}/lawyer/clients/{UID}/doc-request", json={"doc": DC, "text": f"TEST_ Por favor envie {DC}"}, headers=lw)
        r = upload(cl, "ldr_inexistente", "TEST_iter86_C.png")
        assert r.status_code == 200
        time.sleep(3)
        assert status(DC) == "pendente"

    def test_summary_documents(self, lw):
        time.sleep(2)
        s = requests.get(f"{BASE}/lawyer/clients/{UID}/summary", headers=lw).json()
        names = [d["filename"] for d in s["documents"]]
        assert "TEST_iter86_A.png" in names
        d = s["documents"][0]
        assert set(("doc_id", "filename", "kind", "date", "summary", "internal")) <= set(d) and isinstance(d["internal"], bool)
        assert DC in s["pending"] and DA not in s["pending"]
