# Iter88: Dossiê de Compliance v6 — termos, cofre volátil gov.br, hard-delete, créditos e conferência por IA
import os, time, uuid, random, subprocess, json
from datetime import datetime, timezone, timedelta
import pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")
CREATED = []


def _cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def _signup(**extra):
    email = f"test_iter88_{uuid.uuid4().hex[:8]}@example.com"
    body = {"email": email, "password": "teste123", "name": "TEST Iter88", "phone": "11987654321", **extra}
    return requests.post(f"{BASE_URL}/api/auth/signup", json=body), email


def _new_user():
    r, email = _signup(accept_terms=True)
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED.append(d["user"]["user_id"])
    return d["user"]["user_id"], {"Authorization": f"Bearer {d['session_token']}"}


def _inproc(*args):
    out = subprocess.run(["python", "/app/backend/tests/iter88_inproc.py", *args], capture_output=True, text=True, cwd="/app/backend", timeout=90)
    return json.loads(out.stdout.strip().splitlines()[-1])


@pytest.fixture(scope="module")
def admin_h():
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"})
    if r.status_code != 200:
        pytest.skip("admin login failed")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def _cleanup():
    yield
    for uid in CREATED:
        for c in ("users", "documents", "notifications", "cnis_extraction_logs", "credit_ledger", "conferences", "triages", "audit_log", "gov_credentials", "user_sessions"):
            DB[c].delete_many({"user_id": uid})


# ---- Termos (signup)
def test_signup_without_terms_400():
    r, email = _signup(accept_terms=False)
    assert r.status_code == 400 and r.json()["detail"] == "aceite_termos_obrigatorio"
    assert DB.users.find_one({"email": email}) is None
    # sem o campo (bypass do conftest, que injeta True nos testes antigos)
    import conftest
    email2 = f"test_iter88_{uuid.uuid4().hex[:8]}@example.com"
    r2 = conftest._orig_request(requests.Session(), "POST", f"{BASE_URL}/api/auth/signup",
                                json={"email": email2, "password": "teste123", "name": "TEST Iter88", "phone": "11987654321"})
    assert r2.status_code == 400 and DB.users.find_one({"email": email2}) is None


def test_signup_with_terms_records_ip_utc_version():
    uid, _ = _new_user()
    u = DB.users.find_one({"user_id": uid})
    assert u["terms_version"] == "2026-11-v6"
    assert u.get("terms_ip")
    assert isinstance(u["terms_accepted_at"], datetime)


# ---- Cofre volátil gov.br
def test_gov_vault_full_flow(admin_h):
    uid, h = _new_user()
    pw = f"TEST_senha_{uuid.uuid4().hex[:6]}"
    r = requests.post(f"{BASE_URL}/api/gov-credentials", headers=h, json={"login": "52998224725", "password": pw, "has_2fa": True, "consent": True})
    assert r.status_code == 200 and r.json()["saved"] is True
    # nada de senha/login no banco
    assert DB.gov_credentials.find_one({"user_id": uid}) is None
    logs = list(DB.cnis_extraction_logs.find({"user_id": uid}))
    assert len(logs) == 1 and logs[0]["status"] == "AGUARDANDO_EQUIPE"
    assert logs[0].get("optin_ip")
    assert "login" not in logs[0] and "password" not in logs[0] and "password_enc" not in logs[0]
    assert pw not in json.dumps(logs[0], default=str)
    exp = logs[0]["expires_at"].replace(tzinfo=timezone.utc)
    delta = exp - datetime.now(timezone.utc)
    assert timedelta(days=1, hours=20) < delta < timedelta(days=6), delta
    g = requests.get(f"{BASE_URL}/api/gov-credentials", headers=h).json()
    assert g["saved"] is True and g["expires_at"] and g["has_2fa"] is True
    a = requests.get(f"{BASE_URL}/api/admin/clients/{uid}/gov-credentials", headers=admin_h)
    assert a.status_code == 200 and a.json()["password"] == pw and a.json()["login"] == "52998224725"
    # cliente envia CNIS -> senha destruída
    up = requests.post(f"{BASE_URL}/api/upload", headers=h, files={"file": ("cnis.png", PNG, "image/png")}, data={"kind": "cnis"})
    assert up.status_code == 200, up.text
    time.sleep(4)
    assert requests.get(f"{BASE_URL}/api/admin/clients/{uid}/gov-credentials", headers=admin_h).status_code == 404
    assert requests.get(f"{BASE_URL}/api/gov-credentials", headers=h).json()["saved"] is False
    assert DB.cnis_extraction_logs.find_one({"user_id": uid})["status"] == "CNIS_ANEXADO_EXPURGADO"
    n = requests.get(f"{BASE_URL}/api/notifications", headers=h).json()
    assert any(x["title"] == "Troque a sua senha gov.br" for x in n)


def test_gov_vault_admin_cnis_pdf_purges(admin_h):
    uid, h = _new_user()
    requests.post(f"{BASE_URL}/api/gov-credentials", headers=h, json={"login": "x", "password": "TEST_pw", "consent": True})
    pdf = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
    r = requests.post(f"{BASE_URL}/api/admin/clients/{uid}/cnis", headers=admin_h, files={"file": ("cnis.pdf", pdf, "application/pdf")})
    assert r.status_code == 200, r.text
    time.sleep(4)
    assert requests.get(f"{BASE_URL}/api/admin/clients/{uid}/gov-credentials", headers=admin_h).status_code == 404
    assert DB.cnis_extraction_logs.find_one({"user_id": uid})["status"] == "CNIS_ANEXADO_EXPURGADO"


def test_gov_vault_client_delete(admin_h):
    uid, h = _new_user()
    requests.post(f"{BASE_URL}/api/gov-credentials", headers=h, json={"login": "x", "password": "TEST_pw", "consent": True})
    r = requests.delete(f"{BASE_URL}/api/gov-credentials", headers=h)
    assert r.status_code == 200 and r.json()["deleted"] is True
    assert requests.get(f"{BASE_URL}/api/admin/clients/{uid}/gov-credentials", headers=admin_h).status_code == 404
    assert DB.cnis_extraction_logs.find_one({"user_id": uid})["status"] == "EXCLUIDO_PELO_USUARIO"


def test_gov_consent_required():
    _, h = _new_user()
    r = requests.post(f"{BASE_URL}/api/gov-credentials", headers=h, json={"login": "x", "password": "y", "consent": False})
    assert r.status_code == 400


def test_startup_purge_password_enc():
    fid = f"TEST_iter88_{uuid.uuid4().hex[:6]}"
    DB.gov_credentials.insert_one({"user_id": fid, "login": "x", "password_enc": "abc"})
    try:
        assert _inproc("startup_purge")["ok"]
        d = DB.gov_credentials.find_one({"user_id": fid})
        assert "password_enc" not in d and d.get("purged_at")
        assert DB.gov_credentials.count_documents({"password_enc": {"$exists": True}}) == 0
    finally:
        DB.gov_credentials.delete_one({"user_id": fid})


# ---- Hard delete
def test_hard_delete_client():
    uid, h = _new_user()
    requests.post(f"{BASE_URL}/api/gov-credentials", headers=h, json={"login": "x", "password": "TEST_pw", "consent": True})
    assert requests.post(f"{BASE_URL}/api/upload", headers=h, files={"file": ("a.png", PNG, "image/png")}, data={"kind": "outros"}).status_code == 200
    DB.triages.insert_one({"triage_id": f"TEST_{uuid.uuid4().hex[:6]}", "user_id": uid, "answers": [], "created_at": datetime.now(timezone.utc)})
    DB.notifications.insert_one({"notification_id": f"TEST_{uuid.uuid4().hex[:6]}", "user_id": uid, "title": "TEST", "body": "x", "read": False, "created_at": datetime.now(timezone.utc)})
    assert requests.post(f"{BASE_URL}/api/account/hard-delete", headers=h, json={"confirm": False}).status_code == 400
    r = requests.post(f"{BASE_URL}/api/account/hard-delete", headers=h, json={"confirm": True})
    assert r.status_code == 200 and r.json()["ok"] is True
    for c in ("users", "documents", "triages", "notifications", "cnis_extraction_logs"):
        assert DB[c].count_documents({"user_id": uid}) == 0, c
    assert requests.get(f"{BASE_URL}/api/auth/me", headers=h).status_code == 401


@pytest.mark.parametrize("role", ["admin", "doctor", "lawyer"])
def test_hard_delete_professional_400(role):
    uid, h = _new_user()
    DB.users.update_one({"user_id": uid}, {"$set": {"role": role}})
    r = requests.post(f"{BASE_URL}/api/account/hard-delete", headers=h, json={"confirm": True})
    assert r.status_code == 400 and r.json()["detail"] == "conta_profissional"
    assert DB.users.find_one({"user_id": uid}) is not None


# ---- PDF rodapé
def test_pdf_footer():
    assert _inproc("pdf")["has_footer"] is True


# ---- Créditos + conferência
def test_credits_and_conference():
    uid, h = _new_user()
    g = requests.get(f"{BASE_URL}/api/credits", headers=h).json()
    assert g["balance"] == 0 and g["price"] == 100.0 and g["history"] == [] and g["conferences"] == []
    r = requests.post(f"{BASE_URL}/api/credits/buy", headers=h, json={"qty": 1})
    assert r.status_code == 400 and r.json()["detail"] == "cpf_obrigatorio"
    # sem cnis/ppp
    r = requests.post(f"{BASE_URL}/api/conference", headers=h)
    assert r.status_code == 400 and r.json()["detail"] == "sem_cnis_ppp", r.text
    DB.documents.insert_one({"doc_id": f"doc_TEST_{uuid.uuid4().hex[:8]}", "user_id": uid, "kind": "cnis", "filename": "TEST_cnis.pdf", "deleted_at": None,
                             "created_at": datetime.now(timezone.utc), "content_type": "application/pdf",
                             "analysis": "CNIS de MARIA TESTE, nascida em 10/03/1965 (mulher, 61 anos). Vínculos: Empresa A 01/1990-12/2005 (192 meses); "
                                         "Empresa B 01/2008-06/2020 (150 meses, indicador PEXT em 03/2015-04/2016 = 14 meses). Contribuinte individual 07/2020-10/2026 com PREC-MENOR-MIN em 6 competências. "
                                         "Total aproximado 30 anos de contribuição. Pedido: aposentadoria por idade."})
    r = requests.post(f"{BASE_URL}/api/conference", headers=h)
    assert r.status_code == 402 and r.json()["detail"] == "sem_creditos"
    DB.users.update_one({"user_id": uid}, {"$set": {"cpf": _cpf()}})
    r = requests.post(f"{BASE_URL}/api/credits/buy", headers=h, json={"qty": 1})
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["status"] == "aguardando_pagamento" and b["value"] == 100.0 and b["asaas_payment_id"]
    led = DB.credit_ledger.find_one({"asaas_payment_id": b["asaas_payment_id"]})
    assert led["kind"] == "RECARGA_B2C" and led["status"] == "aguardando_pagamento"
    assert _inproc("markpaid", b["asaas_payment_id"])["ok"]
    assert DB.users.find_one({"user_id": uid})["ai_credits"] == 1
    assert DB.credit_ledger.find_one({"asaas_payment_id": b["asaas_payment_id"]})["status"] == "pago"
    # idempotente
    _inproc("markpaid", b["asaas_payment_id"])
    assert DB.users.find_one({"user_id": uid})["ai_credits"] == 1
    n = requests.get(f"{BASE_URL}/api/notifications", headers=h).json()
    assert any(x["title"] == "Créditos liberados" for x in n)
    r = requests.post(f"{BASE_URL}/api/conference", headers=h, timeout=180)
    assert r.status_code == 200, r.text
    res = r.json()["result"]
    print(json.dumps(res, ensure_ascii=False)[:1500])
    assert res["itens"] and all(i["situacao"] in ("Cumprido", "Não Cumprido") for i in res["itens"])
    assert "sintese" in res
    assert DB.users.find_one({"user_id": uid})["ai_credits"] == 0
    assert DB.credit_ledger.find_one({"user_id": uid, "kind": "CONSUMO_CONFERENCIA"})["qty"] == -1
    g = requests.get(f"{BASE_URL}/api/credits", headers=h).json()
    assert g["balance"] == 0 and len(g["conferences"]) == 1 and len(g["history"]) == 2


# ---- Regressão
def test_regression_login_and_triage():
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "teste@inssfacil.com", "password": "teste123"})
    assert r.status_code == 200
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    assert requests.get(f"{BASE_URL}/api/auth/me", headers=h).json()["email"] == "teste@inssfacil.com"
    for p in ("/api/triage/latest", "/api/documents", "/api/notifications", "/api/credits"):
        rr = requests.get(f"{BASE_URL}{p}", headers=h)
        assert rr.status_code in (200, 404), (p, rr.status_code)
