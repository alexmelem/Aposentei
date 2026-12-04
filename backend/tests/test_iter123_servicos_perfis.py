"""Iteração 123: varredura de serviços por perfil (consumidor/cliente/admin/escritório/contábil/empresa) + rotas GET de apoio (sem 5xx).
Não cria cobrança, não consome crédito, não chama IA. Contas TEST_ criadas são apagadas só pelos ids gravados."""
import os
import random
import uuid

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", ".env"))
_URL = (os.environ.get("EXPO_BACKEND_URL") or os.environ.get("EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
BASE = f"{_URL}/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

SLUGS = ["diagnostico-caso", "relatorio-caso", "relatorio-caso-especial", "revisao-beneficio", "pagamento-nao-recebido",
         "simulacao-beneficio", "recurso-negativa", "preparacao-pericia", "acompanhamento-caso"]
APOIO = ["/conference", "/credits", "/doc-requirements", "/documents", "/triage/history", "/benefit-docs", "/estornos", "/servicos/pedidos",
         "/app/casos/meu/transferencias", "/support/chat", "/auth/me", "/espacos"]
APOIO_OFFICE = ["/office/billing", "/office/billing/orders", "/office/members", "/offices/mine", "/office/transferencias", "/office/cases", "/espaco/servicos"]
TABELA = []  # (servico, perfil, status)
CRIADOS = {"users": [], "offices": []}


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login {email} falhou {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def novo_user(tag):
    email = f"test_it123_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": f"TEST_ {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    r.raise_for_status()
    CRIADOS["users"].append(r.json()["user"]["user_id"])
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def gerar_cnpj():
    b = [random.randint(0, 9) for _ in range(8)] + [0, 0, 0, 1]
    for pesos in ([5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]):
        s = sum(x * p for x, p in zip(b, pesos)) % 11
        b.append(0 if s < 2 else 11 - s)
    return "".join(map(str, b))


@pytest.fixture(scope="session", autouse=True)
def limpeza():
    yield
    for uid in CRIADOS["users"]:
        for o in DB.offices.find({"owner_user_id": uid}, {"_id": 0, "office_id": 1}):
            DB.office_members.delete_many({"office_id": o["office_id"]})
            DB.offices.delete_one({"office_id": o["office_id"]})
        DB.registros_profissionais.delete_many({"user_id": uid}) if "registros_profissionais" in DB.list_collection_names() else None
        DB.user_sessions.delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    print("\nTABELA servico x perfil x status")
    for t in TABELA:
        print(" | ".join(map(str, t)))


# Catálogo público por perfil
@pytest.mark.parametrize("perfil", ["consumidor", "escritorio", "contabil", "empresa"])
def test_catalogo_perfil(perfil):
    r = requests.get(f"{BASE}/catalogo", params={"perfil": perfil}, timeout=30)
    assert r.status_code == 200, r.text
    assert len(r.json()["itens"]) > 0


def test_catalogo_consumidor_slugs():
    it = requests.get(f"{BASE}/catalogo", params={"perfil": "consumidor"}, timeout=30).json()["itens"]
    slugs = {i["slug"] for i in it}
    falta = [s for s in SLUGS if s not in slugs]
    assert not falta, f"faltando no catálogo consumidor: {falta}; tem {sorted(slugs)}"
    for i in it:
        assert "preco_centavos" in i or "preco_mensal_centavos" in i or i.get("modelo") == "gratuito"
        assert "creditos" not in i or not i.get("creditos"), "consumidor não deve ver crédito"


# Página de serviço do consumidor (cliente e admin)
@pytest.mark.parametrize("quem,email,pw", [("cliente", "teste@inssfacil.com", "teste123"), ("admin", "equipe@inssfacil.com", "EquipeINSS2026")])
def test_servico_pagina_por_perfil(quem, email, pw):
    h = login(email, pw)
    erros = []
    for s in SLUGS:
        r = requests.get(f"{BASE}/servicos/{s}/pagina", headers=h, timeout=30)
        d = r.json() if r.status_code == 200 else {}
        TABELA.append((s, quem, r.status_code, f"liberado={d.get('liberado')}", f"exig={len(d.get('exigencias') or [])}"))
        if r.status_code != 200:
            erros.append((s, r.status_code, r.text[:120]))
    assert not erros, erros


def test_servico_inexistente_404():
    h = login("teste@inssfacil.com", "teste123")
    assert requests.get(f"{BASE}/servicos/nao-existe/pagina", headers=h, timeout=30).status_code == 404


# Rotas GET de apoio: nenhum 5xx para cada perfil
@pytest.mark.parametrize("quem,email,pw", [("cliente", "teste@inssfacil.com", "teste123"), ("admin", "equipe@inssfacil.com", "EquipeINSS2026"),
                                           ("dono", "test_owner_desat@exemplo.com", "Teste123!")])
def test_apoio_sem_5xx(quem, email, pw):
    h = login(email, pw)
    rotas = APOIO + APOIO_OFFICE + (["/admin/estornos"] if quem == "admin" else [])
    cincos = []
    for p in rotas:
        r = requests.get(f"{BASE}{p}", headers=h, timeout=30)
        TABELA.append((p, quem, r.status_code))
        if r.status_code >= 500:
            cincos.append((p, r.status_code, r.text[:150]))
    assert not cincos, cincos


def test_admin_estornos_bloqueado_cliente():
    h = login("teste@inssfacil.com", "teste123")
    assert requests.get(f"{BASE}/admin/estornos", headers=h, timeout=30).status_code in (401, 403)


# Espaço escritório do dono de teste
def test_espaco_escritorio_servicos_e_paginas():
    h = login("test_owner_desat@exemplo.com", "Teste123!")
    r = requests.get(f"{BASE}/espaco/servicos", headers=h, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["kind"] == "escritorio" and d["servicos"]
    erros = []
    for x in d["servicos"]:
        p = requests.get(f"{BASE}/espaco/servico/{x['slug']}/pagina", headers=h, timeout=30)
        pj = p.json() if p.status_code == 200 else {}
        TABELA.append((x["slug"], "escritorio", p.status_code, f"pode={x.get('pode')}", f"cred={pj.get('creditos')}", f"saldo={pj.get('saldo')}", f"exig={len(pj.get('exigencias') or [])}"))
        if p.status_code != 200 or "trava" not in pj or "saldo" not in pj or "creditos" not in pj:
            erros.append((x["slug"], p.status_code, p.text[:120]))
    assert not erros, erros


# Espaços novos contábil e empresa (usuário NOVO)
@pytest.mark.parametrize("kind", ["contabil", "empresa"])
def test_espaco_novo_servicos(kind):
    h = novo_user(kind)
    body = {"catalogo": kind, "nome": f"TEST_ Espaco {kind}"}
    if kind == "empresa":
        body["cnpj"] = gerar_cnpj()
    else:
        body["registro"] = {"tipo": "CRC", "numero": "123456", "uf": "SP", "aceite": True}
    r = requests.post(f"{BASE}/espacos", json=body, headers=h, timeout=30)
    assert r.status_code == 200, r.text
    CRIADOS["offices"].append(r.json()["office_id"])
    s = requests.get(f"{BASE}/espaco/servicos", headers=h, timeout=30)
    assert s.status_code == 200, s.text
    sv = s.json()
    assert sv["kind"] == kind and sv["servicos"], sv
    erros = []
    for x in sv["servicos"]:
        p = requests.get(f"{BASE}/espaco/servico/{x['slug']}/pagina", headers=h, timeout=30)
        pj = p.json() if p.status_code == 200 else {}
        TABELA.append((x["slug"], kind, p.status_code, f"pode={x.get('pode')}", f"cred={pj.get('creditos')}", f"saldo={pj.get('saldo')}", f"exig={len(pj.get('exigencias') or [])}"))
        if p.status_code != 200:
            erros.append((x["slug"], p.status_code, p.text[:120]))
    for p in APOIO_OFFICE:
        rr = requests.get(f"{BASE}{p}", headers=h, timeout=30)
        if rr.status_code >= 500:
            erros.append((p, rr.status_code, rr.text[:120]))
    assert not erros, erros


# PIN por CPF: CPF repetido em duas contas não entra; CPF único entra; gravar CPF já usado por outra conta
def test_pin_cpf_duplicado():
    from test_iter122_perfil_pin_cpf_desconto import gerar_cpf, fmt
    cpf = gerar_cpf()
    h1, h2 = novo_user("pin1"), novo_user("pin2")
    u1, u2 = CRIADOS["users"][-2], CRIADOS["users"][-1]
    DB.users.update_one({"user_id": u1}, {"$set": {"cpf": cpf}})
    assert requests.put(f"{BASE}/auth/pin", json={"pin": "2468"}, headers=h1, timeout=30).status_code == 200
    ok = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": cpf, "pin": "2468"}, timeout=30)
    assert ok.status_code == 200 and ok.json().get("session_token"), ok.text
    DB.users.update_one({"user_id": u2}, {"$set": {"cpf": fmt(cpf)}})
    dup = requests.post(f"{BASE}/auth/pin/entrar", json={"cpf": cpf, "pin": "2468"}, timeout=30)
    TABELA.append(("pin-cpf-duplicado", "login", dup.status_code))
    assert dup.status_code in (400, 401, 403, 409), dup.text
    # gravar pela API o CPF de outra conta (deveria ser recusado com 409)
    DB.users.update_one({"user_id": u2}, {"$unset": {"cpf": ""}})
    r = requests.put(f"{BASE}/profile", json={"cpf": fmt(cpf)}, headers=h2, timeout=30)
    TABELA.append(("put-profile-cpf-de-outra-conta", "cliente", r.status_code))
    assert r.status_code == 409, f"PUT /profile aceitou CPF já usado por outra conta: {r.status_code} {r.text[:120]}"
