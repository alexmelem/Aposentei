# Iter242: CRM adaptado por tipo de espaço (escritorio / contabil / empresa) — nomes dos funis, etapas, categorias, áreas e termos
import os
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
OWNER_OFFICE = "of_a9afc3c07a08"


def _tok(uid):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())},
                      os.environ["JWT_SECRET"], algorithm="HS256")


def _h(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def S():
    uid = f"user_TEST_mod{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_Modelo", "role": "patient", "ai_credits": 2,
                         "created_at": datetime.now(timezone.utc)})
    tok = _tok(uid)
    r1 = requests.post(f"{API}/offices", headers=_h(tok), json={"name": "TEST_Contábil", "kind": "contabil"}, timeout=30)
    assert r1.status_code == 200, r1.text
    r2 = requests.post(f"{API}/offices", headers=_h(tok), json={"name": "TEST_Empresa", "kind": "empresa"}, timeout=30)
    assert r2.status_code == 200, r2.text
    d = {"uid": uid, "tok": tok, "cont": r1.json()["office_id"], "emp": r2.json()["office_id"], "clients": [], "tarefas": []}
    # iter243: CRM agora exige ativação (2 créditos/mês); os espaços TEST ficam ativos direto no banco
    db.offices.update_many({"office_id": {"$in": [d["cont"], d["emp"]]}}, {"$set": {"crm_ativo_ate": datetime.now(timezone.utc) + timedelta(days=1), "crm_renovar": False}})
    yield d
    db.office_clients.delete_many({"client_id": {"$in": d["clients"]}})
    db.office_cases.delete_many({"client_id": {"$in": d["clients"]}})
    db.office_crm_contatos.delete_many({"client_id": {"$in": d["clients"]}})
    db.office_crm_tarefas.delete_many({"tarefa_id": {"$in": d["tarefas"]}})
    db.office_members.delete_many({"user_id": uid, "office_id": {"$in": [d["cont"], d["emp"]]}})
    db.offices.delete_many({"office_id": {"$in": [d["cont"], d["emp"]]}})
    db.users.delete_one({"user_id": uid})


def _ativar(S, oid):
    r = requests.post(f"{API}/espacos/ativo", headers=_h(S["tok"]), json={"office_id": oid}, timeout=30)
    assert r.status_code == 200, r.text


def _labels(d):
    return {f["key"]: (f["label"], [e["label"] for e in f["etapas"]]) for f in d["funis"]}


class TestContabil:
    def test_funil_nomes(self, S):
        _ativar(S, S["cont"])
        d = requests.get(f"{API}/office/crm/funil", headers=_h(S["tok"]), timeout=30).json()
        assert d["modelo"]["tipo"] == "contabil"
        assert _labels(d) == {"captacao": ("Prospecção", ["Contato inicial", "Proposta de honorários", "Contrato"]),
                              "trabalho": ("Carteira", ["Implantação", "Escrituração do mês", "Obrigações e guias", "Fechamento", "Pendências com o cliente", "Encerrado"])}
        t = d["modelo"]["termos"]
        assert t["valor"] == "Mensalidade" and t["iniciar"] == "Iniciar atendimento" and t["titulo_funil"] == "Carteira de clientes" and t["pessoa"] == "Cliente"
        assert "MEI" in d["modelo"]["areas"] and "Previdenciário" not in d["modelo"]["areas"]
        assert [e["key"] for e in d["etapas"]] == ["triagem", "proposta", "contrato", "documentacao", "analise", "protocolo", "acompanhamento", "recurso", "concluido"]

    def test_tarefas_categorias(self, S):
        _ativar(S, S["cont"])
        d = requests.get(f"{API}/office/crm/tarefas", headers=_h(S["tok"]), timeout=30).json()
        assert {c["key"]: c["label"] for c in d["categorias"]} == {"peticao": "Obrigações acessórias", "audiencia": "Guias e impostos",
                                                                    "diligencia": "Folha e eSocial", "prazo": "Documentos do cliente", "outro": "Outras"}
        assert d["termos"]["titulo_tarefas"] == "Rotina contábil"

    def test_passagem_contrato_para_carteira(self, S):
        _ativar(S, S["cont"])
        r = requests.post(f"{API}/office/crm/clientes", headers=_h(S["tok"]), json={"name": "TEST_Padaria", "etapa": "contrato", "area": "MEI", "honorarios": 350}, timeout=30)
        assert r.status_code == 200, r.text
        cid = r.json()["client_id"]; S["clients"].append(cid)
        g = requests.get(f"{API}/office/crm/clientes/{cid}", headers=_h(S["tok"]), timeout=30).json()
        assert g["termos"]["valor"] == "Mensalidade" and g["cliente"]["etapa_nome"] == "Contrato" and not g["cliente"]["contratado_em"]
        assert any(c["texto"] == "Cliente cadastrado na etapa Contrato." for c in g["contatos"])
        assert requests.patch(f"{API}/office/crm/clientes/{cid}", headers=_h(S["tok"]), json={"etapa": "documentacao"}, timeout=30).status_code == 200
        g = requests.get(f"{API}/office/crm/clientes/{cid}", headers=_h(S["tok"]), timeout=30).json()
        assert g["cliente"]["funil"] == "trabalho" and g["cliente"]["etapa_nome"] == "Implantação" and g["cliente"]["contratado_em"]
        assert any(c["texto"] == "Contrato assinado: enviado para Carteira (Implantação)." for c in g["contatos"]), [c["texto"] for c in g["contatos"]]
        requests.patch(f"{API}/office/crm/clientes/{cid}", headers=_h(S["tok"]), json={"etapa": "analise"}, timeout=30)
        g = requests.get(f"{API}/office/crm/clientes/{cid}", headers=_h(S["tok"]), timeout=30).json()
        assert any(c["texto"] == "Etapa: Implantação → Escrituração do mês." for c in g["contatos"])

    def test_cliente_direto_na_carteira(self, S):
        _ativar(S, S["cont"])
        r = requests.post(f"{API}/office/crm/clientes", headers=_h(S["tok"]), json={"name": "TEST_Mercado", "etapa": "analise"}, timeout=30)
        cid = r.json()["client_id"]; S["clients"].append(cid)
        g = requests.get(f"{API}/office/crm/clientes/{cid}", headers=_h(S["tok"]), timeout=30).json()
        assert g["cliente"]["contratado_em"]
        assert any(c["texto"] == "Cliente cadastrado direto em Carteira (Escrituração do mês)." for c in g["contatos"]), [c["texto"] for c in g["contatos"]]

    def test_tarefa_categoria_e_contadores(self, S):
        _ativar(S, S["cont"])
        now = datetime.now(timezone.utc)
        for titulo, cat, prazo in (("TEST_DAS atrasado", "audiencia", now - timedelta(hours=1)), ("TEST_Futuro", "peticao", now + timedelta(days=3))):
            r = requests.post(f"{API}/office/crm/tarefas", headers=_h(S["tok"]), json={"titulo": titulo, "categoria": cat, "prazo": prazo.isoformat(), "lembrete_email": False}, timeout=30)
            assert r.status_code == 200, r.text
            S["tarefas"].append(r.json()["tarefa_id"])
        d = requests.get(f"{API}/office/crm/tarefas", headers=_h(S["tok"]), timeout=30).json()
        cats = {c["key"]: c["count"] for c in d["categorias"]}
        assert cats["audiencia"] == 1 and cats["peticao"] == 1
        assert d["atrasadas"] == 1 and d["hoje"] == 0  # tarefa vencida há 1h conta só como atrasada

    def test_categoria_invalida(self, S):
        _ativar(S, S["cont"])
        r = requests.post(f"{API}/office/crm/tarefas", headers=_h(S["tok"]), json={"titulo": "TEST_x", "categoria": "nao_existe", "prazo": datetime.now(timezone.utc).isoformat()}, timeout=30)
        assert r.status_code == 422


class TestEmpresa:
    def test_espacos_e_troca(self, S):
        _ativar(S, S["emp"])
        e = requests.get(f"{API}/espacos", headers=_h(S["tok"]), timeout=30).json()["espacos"]
        atual = [x for x in e if x["atual"]]
        assert len(atual) == 1 and atual[0]["office_id"] == S["emp"] and atual[0]["tipo"] == "empresa"
        assert {x["tipo"] for x in e} == {"contabil", "empresa"}

    def test_funil_nomes(self, S):
        _ativar(S, S["emp"])
        d = requests.get(f"{API}/office/crm/funil", headers=_h(S["tok"]), timeout=30).json()
        assert d["modelo"]["tipo"] == "empresa"
        assert _labels(d) == {"captacao": ("Solicitações", ["Nova solicitação", "Levantamento", "Aprovada"]),
                              "trabalho": ("Execução", ["Documentos (PPP, laudos)", "Análise", "Envio ao INSS / eSocial", "Acompanhamento", "Pendências", "Concluída"])}
        t = d["modelo"]["termos"]
        assert t["pessoa"] == "Colaborador" and t["pessoas"] == "Colaboradores" and t["iniciar"] == "Iniciar execução" and t["titulo_funil"] == "Solicitações dos colaboradores"
        assert "PPP e insalubridade" in d["modelo"]["areas"]

    def test_tarefas_categorias(self, S):
        _ativar(S, S["emp"])
        d = requests.get(f"{API}/office/crm/tarefas", headers=_h(S["tok"]), timeout=30).json()
        assert [c["label"] for c in d["categorias"]] == ["PPP e laudos", "Afastamentos e INSS", "eSocial", "Rescisões", "Outras"]
        assert d["termos"]["tarefa_ex"] == "Ex.: Emitir PPP do colaborador"

    def test_colaborador_detalhe_e_historico(self, S):
        _ativar(S, S["emp"])
        r = requests.post(f"{API}/office/crm/clientes", headers=_h(S["tok"]), json={"name": "TEST_Joao Colab", "etapa": "contrato"}, timeout=30)
        cid = r.json()["client_id"]; S["clients"].append(cid)
        requests.patch(f"{API}/office/crm/clientes/{cid}", headers=_h(S["tok"]), json={"etapa": "documentacao"}, timeout=30)
        g = requests.get(f"{API}/office/crm/clientes/{cid}", headers=_h(S["tok"]), timeout=30).json()
        assert g["termos"]["pessoa"] == "Colaborador"
        txt = [c["texto"] for c in g["contatos"]]
        assert "Colaborador cadastrado na etapa Aprovada." in txt and "Solicitação aprovada: enviado para Execução (Documentos (PPP, laudos))." in txt, txt

    def test_isolamento_entre_espacos(self, S):
        _ativar(S, S["emp"])
        d = requests.get(f"{API}/office/crm/funil", headers=_h(S["tok"]), timeout=30).json()
        ids = {c["client_id"] for c in d["clientes"]}
        assert not (set(S["clients"][:2]) & ids)  # clientes do espaço contábil não aparecem na empresa

    def test_volta_para_contabil(self, S):
        _ativar(S, S["cont"])
        d = requests.get(f"{API}/office/crm/funil", headers=_h(S["tok"]), timeout=30).json()
        assert d["modelo"]["tipo"] == "contabil" and d["funis"][1]["label"] == "Carteira"


class TestRegressaoEscritorio:
    def test_owner_juridico(self):
        r = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
        if r.status_code != 200:
            pytest.skip("login do dono falhou")
        tok = r.json()["session_token"]
        e = requests.get(f"{API}/espacos", headers=_h(tok), timeout=30).json()["espacos"]
        assert any(x["atual"] and x["office_id"] == OWNER_OFFICE for x in e)
        d = requests.get(f"{API}/office/crm/funil", headers=_h(tok), timeout=30).json()
        assert d["modelo"]["tipo"] == "escritorio" and d["funis"][0]["label"] == "Captação" and d["funis"][1]["label"] == "Trabalho"
        assert d["modelo"]["termos"]["iniciar"] == "Iniciar trabalho" and "Previdenciário" in d["modelo"]["areas"]
        t = requests.get(f"{API}/office/crm/tarefas", headers=_h(tok), timeout=30).json()
        assert [c["label"] for c in t["categorias"]][:2] == ["Petições", "Audiências"]
