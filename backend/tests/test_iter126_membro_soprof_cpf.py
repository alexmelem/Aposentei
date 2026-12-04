"""Iteração 126: (1) convidado aceita convite -> perfil_inicial='membro' + espaço ativo; (2) consumidor sem vínculo (offices/mine vazio);
(3) sem CPF repetido em db.users. Contas TEST_ criadas são apagadas só pelos ids gravados."""
import re
import uuid
from collections import defaultdict

import pytest
import requests

from test_iter123_servicos_perfis import BASE, DB

CRIADOS = {"users": [], "offices": []}


def signup(tag, email=None):
    email = email or f"test_it126_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": f"TEST_ {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    r.raise_for_status()
    CRIADOS["users"].append(r.json()["user"]["user_id"])
    return email, {"Authorization": f"Bearer {r.json()['session_token']}"}


def dono_com_convite(convidado_email):
    _, h = signup("dono")
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "escritorio"}, headers=h, timeout=30)
    r = requests.post(f"{BASE}/espacos", json={"catalogo": "escritorio", "nome": "TEST_ Escritorio 126", "registro": {"tipo": "OAB", "numero": "123456", "uf": "SP", "aceite": True}}, headers=h, timeout=30)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    CRIADOS["offices"].append(oid)
    r = requests.post(f"{BASE}/office/invites", json={"email": convidado_email, "role": "apoio"}, headers=h, timeout=30)
    assert r.status_code == 200, r.text
    return oid, r.json()["invite_token"], h


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    yield
    for oid in CRIADOS["offices"]:
        DB.office_clients.delete_many({"office_id": oid})
        DB.office_members.delete_many({"office_id": oid})
        DB.offices.delete_one({"office_id": oid})
    for uid in CRIADOS["users"]:
        DB.registros_declarados.delete_many({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})
        DB.acesso_sessoes.delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


# (1) conta nova aceita convite pelo fluxo /convite/<token> -> membro
def test_conta_nova_aceita_convite_vira_membro():
    email = f"test_it126_conv_{uuid.uuid4().hex[:6]}@example.com"
    oid, tok, _ = dono_com_convite(email)
    _, h = signup("conv", email)
    me = requests.get(f"{BASE}/auth/me", headers=h, timeout=30).json()
    assert me.get("perfil_inicial") in (None, ""), me.get("perfil_inicial")
    r = requests.post(f"{BASE}/convites/{tok}/aceitar", headers=h, timeout=30)
    assert r.status_code == 200, r.text
    assert r.json()["office_id"] == oid
    me = requests.get(f"{BASE}/auth/me", headers=h, timeout=30).json()
    assert me.get("perfil_inicial") == "membro", f"perfil_inicial={me.get('perfil_inicial')!r}"


def test_convite_aceito_espaco_ativo():
    email = f"test_it126_ativo_{uuid.uuid4().hex[:6]}@example.com"
    oid, tok, _ = dono_com_convite(email)
    _, h = signup("ativo", email)
    assert requests.post(f"{BASE}/convites/{tok}/aceitar", headers=h, timeout=30).status_code == 200
    esp = requests.get(f"{BASE}/espacos", headers=h, timeout=30).json()["espacos"]
    assert [e["office_id"] for e in esp if e["atual"]] == [oid]
    mine = requests.get(f"{BASE}/offices/mine", headers=h, timeout=30).json()
    assert any(o.get("office_id") == oid for o in mine)


# (1) conta que já tinha perfil (consumidor) mantém o perfil ao aceitar
def test_consumidor_mantem_perfil_ao_aceitar():
    email = f"test_it126_cons_{uuid.uuid4().hex[:6]}@example.com"
    _, tok, _ = dono_com_convite(email)
    _, h = signup("cons", email)
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=h, timeout=30)
    assert requests.post(f"{BASE}/convites/{tok}/aceitar", headers=h, timeout=30).status_code == 200
    assert requests.get(f"{BASE}/auth/me", headers=h, timeout=30).json().get("perfil_inicial") == "consumidor"


# (1b) rota antiga de aceite por código (perfil-convite usa /escritorio?convite=1)
def test_rota_antiga_accept_nao_quebra():
    email = f"test_it126_old_{uuid.uuid4().hex[:6]}@example.com"
    _, tok, _ = dono_com_convite(email)
    _, h = signup("old", email)
    r = requests.post(f"{BASE}/offices/invites/{tok}/accept", headers=h, timeout=30)
    assert r.status_code == 200, f"{r.status_code} {r.text[:200]}"
    assert requests.get(f"{BASE}/auth/me", headers=h, timeout=30).json().get("perfil_inicial") == "membro"


def test_convite_email_errado_recusado():
    email = f"test_it126_x_{uuid.uuid4().hex[:6]}@example.com"
    _, tok, _ = dono_com_convite(email)
    _, h = signup("outro")
    r = requests.post(f"{BASE}/convites/{tok}/aceitar", headers=h, timeout=30)
    assert r.status_code == 403 and r.json()["detail"]["codigo"] == "TR-07"


# (2) consumidor não tem vínculo: offices/mine vazio (SoProfissional mostra o cartão)
def test_consumidor_offices_mine_vazio():
    r = requests.post(f"{BASE}/auth/login", json={"email": "teste@inssfacil.com", "password": "teste123"}, timeout=30)
    assert r.status_code == 200
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    assert requests.get(f"{BASE}/offices/mine", headers=h, timeout=30).json() == []


# (3) nenhum CPF repetido (normalizado) e revisao@aposentei.com manteve o CPF
def test_sem_cpf_repetido():
    m = defaultdict(list)
    for u in DB.users.find({"cpf": {"$nin": [None, ""]}}, {"_id": 0, "cpf": 1, "email": 1}):
        m[re.sub(r"\D", "", str(u["cpf"]))].append(u["email"])
    assert {k: v for k, v in m.items() if len(v) > 1} == {}


def test_revisao_manteve_cpf():
    u = DB.users.find_one({"email": "revisao@aposentei.com"}, {"_id": 0, "cpf": 1})
    assert u and len(re.sub(r"\D", "", str(u.get("cpf") or ""))) == 11


def test_pin_por_cpf_revisao_nao_recusa_por_duplicado():
    u = DB.users.find_one({"email": "revisao@aposentei.com"}, {"_id": 0, "cpf": 1})
    d = re.sub(r"\D", "", u["cpf"])
    fmt = f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"
    assert DB.users.count_documents({"cpf": {"$in": [d, fmt]}, "deletion_requested_at": None}) == 1
