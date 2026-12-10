# Iter234: reteste das correções da iter233 (nome legível em espaco-servico, transferência sem rótulos crus/duplicados, rotas 410 removidas)
import os
import uuid
import pytest
import requests
from datetime import datetime, timezone
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

OUTROS = ["folha-pagamento", "auditoria-exposicao", "simulacao-desoneracao"]


def _tok(r):
    j = r.json()
    return j.get("token") or j.get("access_token") or j.get("session_token")


@pytest.fixture(scope="module")
def cli():
    r = requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("login cliente falhou")
    return {"Authorization": f"Bearer {_tok(r)}"}


@pytest.fixture(scope="module")
def off():
    r = requests.post(f"{BASE}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("login escritório falhou")
    return {"Authorization": f"Bearer {_tok(r)}"}


# Nome legível do serviço de outro perfil
class TestNomeServico:
    @pytest.mark.parametrize("slug", OUTROS)
    def test_servico_nome(self, off, slug):
        r = requests.get(f"{BASE}/espaco/servico/{slug}", headers=off, timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        print(slug, j)
        assert j.get("nome") and j["nome"] != slug

    @pytest.mark.parametrize("slug", OUTROS)
    def test_pagina_nome(self, off, slug):
        r = requests.get(f"{BASE}/espaco/servico/{slug}/pagina", headers=off, timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        print(slug, "pagina nome:", j.get("nome"), "creditos:", j.get("creditos"))
        assert j.get("nome") and j["nome"] != slug


# Transferência: rótulo humano para carta_ppp e sem repetição
class TestTransfDocs:
    tid = None
    docs = []

    def test_docs_rotulo_e_unicos(self, cli, off):
        u = DB.users.find_one({"email": "teste@inssfacil.com"}, {"user_id": 1})
        now = datetime.now(timezone.utc)
        for i in range(2):  # mesmo arquivo 2x
            d = f"TEST_doc_{uuid.uuid4().hex[:8]}"
            DB.documents.insert_one({"doc_id": d, "user_id": u["user_id"], "kind": "carta_ppp", "filename": "TEST_carta_ppp_dup.pdf", "created_at": now, "deleted_at": None, "analysis": None})
            TestTransfDocs.docs.append(d)
        r = requests.post(f"{BASE}/app/casos/meu/transferencia", json={"itens": ["documentos"], "consentimento": True}, headers=cli, timeout=30)
        assert r.status_code == 200, r.text
        TestTransfDocs.tid = r.json()["transf_id"]
        assert requests.post(f"{BASE}/office/transferencias/resgatar", json={"codigo": r.json()["codigo"]}, headers=off, timeout=30).status_code == 200
        det = requests.get(f"{BASE}/office/transferencias/{TestTransfDocs.tid}", headers=off, timeout=30).json()
        docs = det.get("documentos") or []
        mine = [x for x in docs if x.get("filename") == "TEST_carta_ppp_dup.pdf"]
        assert len(mine) == 1, mine
        assert mine[0]["tipo"] == "Carta de pedido do PPP"
        pares = [(x.get("tipo"), x.get("filename")) for x in docs]
        assert len(pares) == len(set(pares)), "documentos repetidos"
        assert not any("_" in (x.get("tipo") or "") for x in docs), [x.get("tipo") for x in docs]

    @classmethod
    def teardown_class(cls):
        if cls.docs:
            DB.documents.delete_many({"doc_id": {"$in": cls.docs}})
        if cls.tid:
            DB.transferencias.delete_many({"transf_id": cls.tid})


# Rotas antigas (procuração, repasses, agendamento) continuam bloqueadas
class TestRotasEncerradas:
    @pytest.mark.parametrize("path", ["/legal-docs/status", "/admin/finance/split-report", "/appointments"])
    def test_410(self, cli, path):
        assert requests.get(f"{BASE}{path}", headers=cli, timeout=30).status_code in (404, 410)
