# Iter233: pedidos de suporte (usuário -> equipe), código do cliente para o advogado (ponta a ponta) e reteste ppp_analise iter232
import os
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def _tok(r):
    j = r.json()
    return j.get("token") or j.get("access_token") or j.get("session_token")


@pytest.fixture(scope="module")
def cli():
    r = requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login cliente falhou {r.status_code} {r.text[:200]}")
    return {"Authorization": f"Bearer {_tok(r)}"}


@pytest.fixture(scope="module")
def adm():
    r = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("login equipe falhou")
    return {"Authorization": f"Bearer {_tok(r)}"}


@pytest.fixture(scope="module")
def off():
    r = requests.post(f"{BASE}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("login escritório falhou")
    return {"Authorization": f"Bearer {_tok(r)}"}


# Pedidos de suporte
class TestSuporte:
    created = []

    def test_criar_e_listar(self, cli):
        r = requests.post(f"{BASE}/suporte/pedidos", json={"assunto": "servico", "mensagem": "TEST_ pedido de suporte iter233"}, headers=cli, timeout=30)
        assert r.status_code == 200, r.text
        p = r.json()
        assert p["status"] == "aberto" and p["assunto_nome"] == "Um serviço não funcionou" and "_id" not in p
        TestSuporte.created.append(p["pedido_id"])
        g = requests.get(f"{BASE}/suporte/pedidos", headers=cli, timeout=30).json()
        assert any(x["pedido_id"] == p["pedido_id"] for x in g)

    def test_validacao(self, cli):
        assert requests.post(f"{BASE}/suporte/pedidos", json={"assunto": "x", "mensagem": "abc"}, headers=cli, timeout=30).status_code == 422
        r = requests.post(f"{BASE}/suporte/pedidos", json={"assunto": "inexistente", "mensagem": "TEST_ assunto invalido vira outro"}, headers=cli, timeout=30)
        assert r.status_code == 200 and r.json()["assunto"] == "outro"
        TestSuporte.created.append(r.json()["pedido_id"])

    def test_sem_auth(self):
        assert requests.get(f"{BASE}/suporte/pedidos", timeout=30).status_code in (401, 403)

    def test_cliente_nao_acessa_admin(self, cli):
        assert requests.get(f"{BASE}/admin/suporte/pedidos", headers=cli, timeout=30).status_code in (401, 403)

    def test_admin_responde_e_conclui(self, adm, cli):
        pid = TestSuporte.created[0]
        lst = requests.get(f"{BASE}/admin/suporte/pedidos", params={"status": "aberto"}, headers=adm, timeout=30).json()
        assert any(x["pedido_id"] == pid for x in lst)
        assert requests.post(f"{BASE}/admin/suporte/pedidos/{pid}", json={"resposta": "", "concluir": False}, headers=adm, timeout=30).status_code == 422
        assert requests.post(f"{BASE}/admin/suporte/pedidos/sp_naoexiste", json={"resposta": "x"}, headers=adm, timeout=30).status_code == 404
        r = requests.post(f"{BASE}/admin/suporte/pedidos/{pid}", json={"resposta": "TEST_ resposta da equipe"}, headers=adm, timeout=30)
        assert r.status_code == 200 and r.json()["status"] == "respondido"
        g = [x for x in requests.get(f"{BASE}/suporte/pedidos", headers=cli, timeout=30).json() if x["pedido_id"] == pid][0]
        assert g["respostas"][-1]["texto"] == "TEST_ resposta da equipe"
        r = requests.post(f"{BASE}/admin/suporte/pedidos/{pid}", json={"concluir": True}, headers=adm, timeout=30)
        assert r.status_code == 200 and r.json()["status"] == "concluido"
        lst = requests.get(f"{BASE}/admin/suporte/pedidos", params={"status": "concluido"}, headers=adm, timeout=30).json()
        assert any(x["pedido_id"] == pid for x in lst)

    @classmethod
    def teardown_class(cls):
        if cls.created:
            DB.support_pedidos.delete_many({"pedido_id": {"$in": cls.created}})
            DB.notifications.delete_many({"title": "A equipe respondeu", "body": {"$regex": "pedido de suporte"}, "created_at": {"$exists": True}, "user_id": {"$exists": True}, "_test_skip": {"$exists": True}})


# Código do cliente -> advogado
class TestTransferencia:
    tids = []

    def test_ponta_a_ponta(self, cli, off):
        assert requests.post(f"{BASE}/app/casos/meu/transferencia", json={"itens": ["relatorio"], "consentimento": False}, headers=cli, timeout=30).status_code == 400
        r = requests.post(f"{BASE}/app/casos/meu/transferencia", json={"itens": ["relatorio", "documentos"], "consentimento": True}, headers=cli, timeout=30)
        assert r.status_code == 200, r.text
        cod, tid = r.json()["codigo"], r.json()["transf_id"]
        TestTransferencia.tids.append(tid)
        assert len(cod) == 6
        res = requests.post(f"{BASE}/office/transferencias/resgatar", json={"codigo": cod}, headers=off, timeout=30)
        assert res.status_code == 200, res.text
        assert res.json()["status"] == "vinculada"
        # uso único
        assert requests.post(f"{BASE}/office/transferencias/resgatar", json={"codigo": cod}, headers=off, timeout=30).status_code == 404
        lst = requests.get(f"{BASE}/office/transferencias", headers=off, timeout=30).json()
        assert any(x["transf_id"] == tid for x in lst)
        det = requests.get(f"{BASE}/office/transferencias/{tid}", headers=off, timeout=30)
        assert det.status_code == 200, det.text
        print("DETALHE keys:", list(det.json().keys()))
        meus = requests.get(f"{BASE}/app/casos/meu/transferencias", headers=cli, timeout=30).json()
        assert [x for x in meus if x["transf_id"] == tid][0]["status"] == "vinculada"
        # revogar -> escritório perde acesso
        assert requests.delete(f"{BASE}/app/casos/meu/transferencia/{tid}", headers=cli, timeout=30).status_code == 200
        assert requests.get(f"{BASE}/office/transferencias/{tid}", headers=off, timeout=30).status_code == 403

    @classmethod
    def teardown_class(cls):
        if cls.tids:
            DB.transferencias.delete_many({"transf_id": {"$in": cls.tids}})
