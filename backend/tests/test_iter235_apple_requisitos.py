# Iter 235: exigências da Apple — telefone opcional, aceite da IA (428 consentimento_ia), gov.br encerrado (410)
import io
import os
import time

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def _cpf():
    from conftest import cpf_valido
    return cpf_valido()


def _pdf_cnis() -> bytes:
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    linhas = ["CADASTRO NACIONAL DE INFORMACOES SOCIAIS - CNIS", "Extrato Previdenciario", "Nome: TEST_ Maria Teste  CPF 998.569.829-01",
              "Nascimento: 10/05/1965", "Seq 1 NIT 123.45678.90-1 Empresa TEST_ METALURGICA LTDA CNPJ 00.000.000/0001-00",
              "Data Inicio 01/02/1990 Data Fim 30/06/2005 Tipo Empregado", "Seq 2 Empresa TEST_ COMERCIO SA Data Inicio 01/08/2005 Data Fim 31/12/2020",
              "Remuneracoes 01/2019 2.500,00 02/2019 2.500,00 03/2019 2.600,00 04/2019 2.600,00 05/2019 2.700,00"]
    for i, t in enumerate(linhas * 2):
        c.drawString(30, 800 - i * 18, t)
    c.save()
    return buf.getvalue()


def _token_cliente():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["session_token"]


def _token_admin():
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"admin login falhou {r.status_code}")
    return r.json().get("session_token") or r.json().get("token")


def _h(t):
    return {"Authorization": f"Bearer {t}"}


@pytest.fixture(scope="module")
def novo():
    """Usuário TEST_ sem telefone e sem aceite (criado por CPF + PIN)."""
    cpf = _cpf()
    r = requests.post(f"{API}/auth/pin/criar-conta", json={"cpf": cpf, "nome": "TEST_ Sem Telefone", "pin": "4821", "aceite": True}, timeout=30)
    assert r.status_code == 200, r.text
    ultimo = db.contas_cpf_ip.find_one(sort=[("em", -1)])
    if ultimo:
        db.contas_cpf_ip.delete_one({"_id": ultimo["_id"]})
    d = r.json()
    yield {"token": d["session_token"], "user_id": d["user"]["user_id"], "user": d["user"]}
    uid = d["user"]["user_id"]
    db.documents.delete_many({"user_id": uid})
    db.audit_log.delete_many({"user_id": uid})
    db.users.delete_one({"user_id": uid})


# --- Telefone opcional
class TestTelefoneOpcional:
    def test_conta_nova_sem_telefone(self, novo):
        me = requests.get(f"{API}/auth/me", headers=_h(novo["token"]), timeout=30).json()
        assert me["name"] == "TEST_ Sem Telefone"
        assert not me.get("phone")
        assert me.get("ia_consent_at") is None

    def test_contact_so_nome(self, novo):
        r = requests.put(f"{API}/auth/me/contact", json={"name": "TEST_ Sem Telefone 2"}, headers=_h(novo["token"]), timeout=30)
        assert r.status_code == 200, r.text
        me = requests.get(f"{API}/auth/me", headers=_h(novo["token"]), timeout=30).json()
        assert me["name"] == "TEST_ Sem Telefone 2" and not me.get("phone")


# --- Aceite da IA (backend)
class TestConsentimentoIa:
    def test_sem_aceite_explain_428(self, novo):
        r = requests.post(f"{API}/ai/explain", json={"text": "Você contribuiu para o INSS?"}, headers=_h(novo["token"]), timeout=60)
        assert r.status_code == 428, f"{r.status_code} {r.text}"
        assert r.json()["detail"] == "consentimento_ia"

    def test_sem_aceite_support_chat_428(self, novo):
        r = requests.post(f"{API}/support/chat", json={"text": "Oi, como funciona?", "history": []}, headers=_h(novo["token"]), timeout=60)
        assert r.status_code == 428, f"{r.status_code} {r.text[:200]}"

    def test_sem_aceite_cnis_periods_428(self, novo):
        up = requests.post(f"{API}/upload", headers=_h(novo["token"]), data={"kind": "cnis"},
                           files={"file": ("TEST_cnis.pdf", _pdf_cnis(), "application/pdf")}, timeout=60)
        assert up.status_code == 200, up.text
        novo["doc_id"] = up.json()["doc_id"]
        r = requests.post(f"{API}/cnis/periods/{novo['doc_id']}", headers=_h(novo["token"]), timeout=90)
        assert r.status_code == 428, f"{r.status_code} {r.text[:300]}"

    def test_sem_aceite_cnis_analyze_stream_428(self, novo):
        if not novo.get("doc_id"):
            pytest.skip("sem doc")
        r = requests.post(f"{API}/cnis/analyze/{novo['doc_id']}", json={"sexo": "F", "vinculos": []}, headers=_h(novo["token"]), timeout=90)
        assert r.status_code == 428, f"{r.status_code} {r.text[:300]}"

    def test_sem_aceite_document_analyze_428(self, novo):
        if not novo.get("doc_id"):
            pytest.skip("sem doc")
        r = requests.post(f"{API}/documents/{novo['doc_id']}/analyze", headers=_h(novo["token"]), timeout=90)
        assert r.status_code == 428, f"{r.status_code} {r.text[:300]}"

    def test_aceitar_grava_e_audit(self, novo):
        r = requests.post(f"{API}/me/consentimento-ia", json={"aceito": True}, headers=_h(novo["token"]), timeout=30)
        assert r.status_code == 200, r.text
        assert r.json().get("ia_consent_at")
        me = requests.get(f"{API}/auth/me", headers=_h(novo["token"]), timeout=30).json()
        assert me.get("ia_consent_at")
        assert db.audit_log.find_one({"user_id": novo["user_id"], "action": "ia_consent"})
        u = db.users.find_one({"user_id": novo["user_id"]})
        assert u.get("ia_consent_versao") == "ia-v1-2026-12"

    def test_com_aceite_explain_200(self, novo):
        r = requests.post(f"{API}/ai/explain", json={"text": "Você contribuiu para o INSS?"}, headers=_h(novo["token"]), timeout=90)
        assert r.status_code == 200, f"{r.status_code} {r.text[:200]}"
        assert len(r.json()["texto"]) > 5

    def test_com_aceite_cnis_periods_200(self, novo):
        if not novo.get("doc_id"):
            pytest.skip("sem doc")
        r = requests.post(f"{API}/cnis/periods/{novo['doc_id']}", headers=_h(novo["token"]), timeout=120)
        assert r.status_code == 200, f"{r.status_code} {r.text[:300]}"
        assert "vinculos" in r.json()

    def test_retirar_remove(self, novo):
        r = requests.post(f"{API}/me/consentimento-ia", json={"aceito": False}, headers=_h(novo["token"]), timeout=30)
        assert r.status_code == 200
        me = requests.get(f"{API}/auth/me", headers=_h(novo["token"]), timeout=30).json()
        assert me.get("ia_consent_at") is None
        assert db.audit_log.find_one({"user_id": novo["user_id"], "action": "ia_consent_revogado"})
        r2 = requests.post(f"{API}/ai/explain", json={"text": "Você contribuiu?"}, headers=_h(novo["token"]), timeout=60)
        assert r2.status_code == 428, f"{r2.status_code} {r2.text[:200]}"

    def test_admin_nao_bloqueado(self):
        t = _token_admin()
        r = requests.post(f"{API}/ai/explain", json={"text": "Você contribuiu para o INSS?"}, headers=_h(t), timeout=90)
        assert r.status_code == 200, f"{r.status_code} {r.text[:200]}"


# --- gov.br encerrado
class TestGovbrEncerrado:
    def test_protocolo_410(self):
        t = _token_cliente()
        r = requests.post(f"{API}/protocolo", json={"modo": "pre", "gov_login": "99856982901", "gov_password": "x", "consent": True}, headers=_h(t), timeout=30)
        assert r.status_code == 410 and r.json()["detail"] == "servico_encerrado", r.text

    def test_gov_credentials_410(self):
        t = _token_cliente()
        r = requests.post(f"{API}/gov-credentials", json={"login": "99856982901", "password": "x", "consent": True}, headers=_h(t), timeout=30)
        assert r.status_code == 410 and r.json()["detail"] == "servico_encerrado", r.text

    def test_admin_gov_credentials_410(self):
        t = _token_admin()
        u = db.users.find_one({"cpf": "99856982901"}, {"user_id": 1})
        r = requests.get(f"{API}/admin/clients/{u['user_id']}/gov-credentials", headers=_h(t), timeout=30)
        assert r.status_code == 410, r.text

    def test_senhas_apagadas_no_banco(self):
        assert db.gov_credentials.count_documents({"password_enc": {"$exists": True}}) == 0
        assert db.protocolo_service.count_documents({"vault": {"$exists": True}}) == 0
