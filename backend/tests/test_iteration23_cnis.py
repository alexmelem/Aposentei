# Iteration 23: CNIS module (periods/analyze/support/admin attach/webhook) + gov.br consent/delete
import io, os, json, time, uuid, requests, pytest
from datetime import datetime, timezone
from dotenv import load_dotenv
from pymongo import MongoClient
from reportlab.pdfgen import canvas

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
WH_TOKEN = os.environ.get("ASAAS_WEBHOOK_TOKEN")
GOV_LOGIN = "52998224725"
START = datetime.now(timezone.utc)
CREATED = {"docs": [], "pay_id": f"pay_TEST_{uuid.uuid4().hex[:8]}", "event_ids": []}


def _pdf(lines):
    b = io.BytesIO()
    c = canvas.Canvas(b)
    y = 800
    for ln in lines:
        c.drawString(40, y, ln)
        y -= 18
    c.save()
    return b.getvalue()


CNIS_LINES = [
    "INSTITUTO NACIONAL DO SEGURO SOCIAL - CNIS - Extrato Previdenciario",
    "Nome: MARIA TESTE  CPF: 529.982.247-25  Data de nascimento: 10/03/1965",
    "Seq 1  Empresa: VIACAO ONIBUS SAO PAULO LTDA  CNPJ 12.345.678/0001-90",
    "Data Inicio 01/02/1985  Data Fim 31/12/1994  Ocupacao CBO 7824 Motorista de onibus",
    "Seq 2  Empresa: COMERCIO DE ALIMENTOS BOM PRECO LTDA  CNPJ 98.765.432/0001-10",
    "Data Inicio 01/03/1995  Data Fim 30/06/2010  Ocupacao CBO 4110 Auxiliar administrativo",
    "Seq 3  CONTRIBUINTE INDIVIDUAL  Data Inicio 01/07/2010  Data Fim 31/12/2025",
    "Remuneracoes registradas mensalmente sem pendencias.",
]


@pytest.fixture(scope="module")
def client_h():
    r = requests.post(f"{API}/auth/login", json={"email": "teste@inssfacil.com", "password": "teste123"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def admin_h():
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def uid():
    return DB.users.find_one({"email": "teste@inssfacil.com"})["user_id"]


@pytest.fixture(scope="module", autouse=True)
def cleanup(uid):
    yield
    # restore gov creds + sexo, delete only what this run created
    h = {"Authorization": f"Bearer {requests.post(f'{API}/auth/login', json={'email': 'teste@inssfacil.com', 'password': 'teste123'}).json()['session_token']}"}
    requests.post(f"{API}/gov-credentials", headers=h, json={"login": GOV_LOGIN, "password": "TEST_senha", "has_2fa": False, "consent": True})
    DB.users.update_one({"user_id": uid}, {"$set": {"sexo": "M"}})
    DB.cnis_support.delete_many({"asaas_payment_id": CREATED["pay_id"]})
    if CREATED["docs"]:
        DB.documents.delete_many({"doc_id": {"$in": CREATED["docs"]}})
    if CREATED["event_ids"]:
        DB.asaas_events.delete_many({"event_id": {"$in": CREATED["event_ids"]}})
    DB.notifications.delete_many({"user_id": uid, "title": {"$in": ["📄 Seu CNIS chegou", "💛 Pagamento do apoio CNIS recebido"]}, "created_at": {"$gte": START}})


def _upload(h, data, name="TEST_cnis.pdf"):
    r = requests.post(f"{API}/upload", headers=h, files={"file": (name, data, "application/pdf")}, data={"kind": "cnis"})
    assert r.status_code == 200, r.text
    CREATED["docs"].append(r.json()["doc_id"])
    return r.json()["doc_id"]


# --- CNIS periods (AI reads vinculos) ---
def test_periods_reads_vinculos(client_h):
    doc = _upload(client_h, _pdf(CNIS_LINES))
    CREATED["doc"] = doc
    r = requests.post(f"{API}/cnis/periods/{doc}", headers=client_h, timeout=120)
    assert r.status_code == 200, r.text
    d = r.json()
    print(json.dumps(d, ensure_ascii=False)[:1500])
    assert d["doc_id"] == doc and isinstance(d["vinculos"], list) and len(d["vinculos"]) >= 2
    for v in d["vinculos"]:
        assert set(v) == {"empresa", "inicio", "fim", "ocupacao", "possivel_especial", "motivo"}
        assert isinstance(v["possivel_especial"], bool)
    assert any(v["possivel_especial"] for v in d["vinculos"]), "motorista de onibus pre-1995 should be flagged"
    assert d["sexo"] in ("M", "F", None)
    saved = DB.documents.find_one({"doc_id": doc}, {"_id": 0, "cnis_periods": 1, "detected_type": 1})
    assert saved["detected_type"] == "cnis" and len(saved["cnis_periods"]) == len(d["vinculos"])


def test_periods_unreadable_pdf(client_h):
    doc = _upload(client_h, _pdf(["x"]), "TEST_blank.pdf")
    r = requests.post(f"{API}/cnis/periods/{doc}", headers=client_h)
    assert r.status_code == 400 and r.json()["detail"] == "cnis_ilegivel"


def test_periods_other_user_doc_404(admin_h):
    r = requests.post(f"{API}/cnis/periods/{CREATED['doc']}", headers=admin_h)
    assert r.status_code == 404


def test_periods_requires_auth():
    assert requests.post(f"{API}/cnis/periods/{CREATED['doc']}").status_code == 401


# --- CNIS analyze (SSE) + saves sexo ---
def test_analyze_stream_and_sexo(client_h, uid):
    body = {"sexo": "F", "vinculos": [{"empresa": "VIACAO ONIBUS SAO PAULO LTDA", "inicio": "01/02/1985", "fim": "31/12/1994", "funcao": "Motorista de ônibus", "confirmado": True}]}
    r = requests.post(f"{API}/cnis/analyze/{CREATED['doc']}", headers=client_h, json=body, stream=True, timeout=180)
    assert r.status_code == 200 and "text/event-stream" in r.headers.get("content-type", "")
    raw = "".join(chunk.decode("utf-8", "ignore") for chunk in r.iter_content(chunk_size=None))
    print(raw[:1500])
    assert "data:" in raw and len(raw) > 300
    assert DB.users.find_one({"user_id": uid})["sexo"] == "F"
    fn = DB.documents.find_one({"doc_id": CREATED["doc"]})["cnis_functions"]
    assert fn[0]["confirmado"] is True and fn[0]["funcao"] == "Motorista de ônibus"


def test_analyze_unreadable_400(client_h):
    r = requests.post(f"{API}/cnis/analyze/{CREATED['docs'][1]}", headers=client_h, json={"sexo": "M", "vinculos": []})
    assert r.status_code == 400 and r.json()["detail"] == "cnis_ilegivel"


# --- gov.br credentials consent / delete ---
def test_gov_delete_then_support_requires_gov(client_h):
    r = requests.delete(f"{API}/gov-credentials", headers=client_h)
    assert r.status_code == 200 and "deleted" in r.json()
    g = requests.get(f"{API}/gov-credentials", headers=client_h).json()
    assert g["saved"] is False and g["login"] is None
    s = requests.get(f"{API}/cnis/support", headers=client_h).json()
    assert s["gov_saved"] is False and s["gov_login"] is None and s["sexo"] == "F"
    r = requests.post(f"{API}/cnis/support", headers=client_h)
    assert r.status_code == 400 and r.json()["detail"] == "gov_obrigatorio"
    r2 = requests.delete(f"{API}/gov-credentials", headers=client_h)
    assert r2.json()["deleted"] is False


def test_gov_save_requires_consent(client_h):
    r = requests.post(f"{API}/gov-credentials", headers=client_h, json={"login": GOV_LOGIN, "password": "x", "has_2fa": False, "consent": False})
    assert r.status_code == 400 and r.json()["detail"] == "consentimento_obrigatorio"


def test_gov_save_stores_consent_text(client_h, uid):
    r = requests.post(f"{API}/gov-credentials", headers=client_h, json={"login": GOV_LOGIN, "password": "TEST_senha", "has_2fa": True, "consent": True})
    assert r.status_code == 200 and r.json()["saved"] is True
    c = DB.gov_credentials.find_one({"user_id": uid})
    assert "vedada a disponibilização a terceiros" in c["consent_text"] and c["consent_at"]
    s = requests.get(f"{API}/cnis/support", headers=client_h).json()
    assert s["gov_saved"] is True and s["gov_login"] == GOV_LOGIN


# --- admin list / auth ---
def test_admin_cnis_support_auth(client_h, admin_h):
    assert requests.get(f"{API}/admin/cnis-support", headers=client_h).status_code == 403
    r = requests.get(f"{API}/admin/cnis-support", headers=admin_h)
    assert r.status_code == 200 and isinstance(r.json(), list)


# --- support flow without real Asaas: seeded TEST pending row -> idempotent POST -> webhook -> admin attach ---
def test_support_idempotent_returns_prev(client_h, uid):
    assert DB.cnis_support.find_one({"user_id": uid, "status": {"$ne": "cancelado"}}) is None, "pre-existing support row; skip to avoid real Asaas"
    DB.cnis_support.insert_one({"user_id": uid, "asaas_payment_id": CREATED["pay_id"], "value": 100.0, "invoice_url": "https://example.com/TEST", "status": "aguardando_pagamento", "created_at": datetime.now(timezone.utc)})
    r = requests.post(f"{API}/cnis/support", headers=client_h)
    assert r.status_code == 200 and r.json()["asaas_payment_id"] == CREATED["pay_id"] and "_id" not in r.json()


def test_admin_list_contains_row(admin_h, uid):
    rows = requests.get(f"{API}/admin/cnis-support", headers=admin_h).json()
    row = next(x for x in rows if x.get("asaas_payment_id") == CREATED["pay_id"])
    assert row["name"] and row["status_label"] == "Aguardando pagamento" and "_id" not in row


def test_webhook_bad_token():
    r = requests.post(f"{API}/webhooks/asaas", headers={"asaas-access-token": "wrong"}, json={"id": "x"})
    assert r.status_code == 401


def test_webhook_payment_received_marks_paid(client_h, uid):
    ev = f"evt_TEST_{uuid.uuid4().hex[:8]}"
    CREATED["event_ids"].append(ev)
    r = requests.post(f"{API}/webhooks/asaas", headers={"asaas-access-token": WH_TOKEN}, json={"id": ev, "event": "PAYMENT_RECEIVED", "payment": {"id": CREATED["pay_id"], "status": "RECEIVED"}})
    assert r.status_code == 200, r.text
    s = requests.get(f"{API}/cnis/support", headers=client_h).json()["support"]
    assert s["status"] == "pago" and s.get("paid_at")
    assert DB.notifications.find_one({"user_id": uid, "title": "💛 Pagamento do apoio CNIS recebido"})


def test_admin_attach_cnis(admin_h, client_h, uid):
    r = requests.post(f"{API}/admin/clients/{uid}/cnis", headers=admin_h, files={"file": ("TEST_cnis_admin.pdf", _pdf(CNIS_LINES), "application/pdf")})
    assert r.status_code == 200, r.text
    doc = r.json()["doc_id"]
    CREATED["docs"].append(doc)
    d = DB.documents.find_one({"doc_id": doc})
    assert d["kind"] == "cnis" and d["user_id"] == uid
    s = requests.get(f"{API}/cnis/support", headers=client_h).json()["support"]
    assert s["status"] == "cnis_anexado" and s["doc_id"] == doc
    det = requests.get(f"{API}/admin/clients/{uid}", headers=admin_h).json()
    assert det["cnis_support"]["status"] == "cnis_anexado"
    assert DB.notifications.find_one({"user_id": uid, "title": "📄 Seu CNIS chegou"})
    docs = requests.get(f"{API}/documents", headers=client_h).json()
    assert any(x["doc_id"] == doc for x in docs)


def test_admin_attach_errors(admin_h, client_h, uid):
    assert requests.post(f"{API}/admin/clients/{uid}/cnis", headers=client_h, files={"file": ("a.pdf", b"x", "application/pdf")}).status_code == 403
    assert requests.post(f"{API}/admin/clients/user_TEST_nope/cnis", headers=admin_h, files={"file": ("a.pdf", b"x", "application/pdf")}).status_code == 404
    r = requests.post(f"{API}/admin/clients/{uid}/cnis", headers=admin_h, files={"file": ("a.pdf", b"", "application/pdf")})
    assert r.status_code == 400 and r.json()["detail"] == "empty_file"
