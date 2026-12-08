# Iter188: assinaturas v3 (49,90/149,90/229,90, ciclos mensal/semestral/anual), Pró inclui marca+peça, pacotes de créditos,
# /conheca, minhas-funções (próximo passo), página do serviço com pacotes e relatórios dos motores.
# Só cria dados TEST_ direto no banco (usuários sem CPF: nenhuma cobrança real) e apaga por id no fim.
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
sys.path.insert(0, "/app/backend/tests")
CLEAN = {"users": [], "offices": [], "orders": [], "pedidos": [], "motor": []}
PRECOS = [49.9, 149.9, 229.9]


def now():
    return datetime.now(timezone.utc)


def H(t):
    return {"Authorization": f"Bearer {t}"}


def mk_user(tag, perfil="consumidor"):
    uid = f"TEST_u188{tag}_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_ It188 {tag}", "role": "user", "perfil_inicial": perfil,
                         "phone": "11999998888", "terms_accepted_at": now(), "created_at": now()})
    CLEAN["users"].append(uid)
    t = int(now().timestamp()) - 5
    return uid, jwt.encode({"sub": uid, "iat": t, "exp": t + 7200}, os.environ["JWT_SECRET"], algorithm="HS256")


def mk_office(tag, sub=None):
    uid, tok = mk_user(tag, "anterior")
    oid = "TEST_of188_" + uuid.uuid4().hex[:8]
    db.offices.insert_one({"office_id": oid, "name": f"TEST_ Escritório {tag}", "kind": "escritorio", "owner_user_id": uid, "active": True, "created_at": now()})
    db.office_members.insert_one({"office_id": oid, "user_id": uid, "email": f"{uid.lower()}@exemplo.com", "role": "proprietario", "status": "ativo", "created_at": now()})
    if sub:
        db.subscriptions.insert_one({"office_id": oid, **sub})
    CLEAN["offices"].append(oid)
    return oid, tok


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for o in CLEAN["orders"]:
        db.billing_orders.delete_one({"order_id": o})
    for oid in CLEAN["offices"]:
        for c in ("offices", "office_members", "subscriptions", "billing_orders", "credit_grants", "consumos", "access_events"):
            db[c].delete_many({"office_id": oid})
    for p in CLEAN["pedidos"]:
        db.servico_pedidos.delete_one({"pedido_id": p})
    for r in CLEAN["motor"]:
        db.motor_resultados.delete_one({"rid": r})
    for uid in CLEAN["users"]:
        for c in ("servico_pedidos", "motor_resultados", "documents", "notifications", "ilim_pf_usos", "ai_custos", "acesso_sessoes"):
            db[c].delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid})


@pytest.fixture(scope="module")
def adm():
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"admin login {r.status_code}")
    j = r.json()
    return j.get("session_token") or j.get("token")


# ---- catálogo: 3 planos por perfil, mesmos preços, 3 ciclos
@pytest.mark.parametrize("perfil,base", [("escritorio", "ilim_escritorio"), ("contabil", "ilim_contador"), ("empresa", "ilim_empresa")])
def test_catalogo_planos(perfil, base):
    r = requests.get(f"{API}/catalogo", params={"perfil": perfil}, timeout=30)
    assert r.status_code == 200, r.text[:200]
    raw = r.json()["planos"]
    planos = raw if isinstance(raw, list) else (raw.get("ilimitados") or raw.get("planos") or list(raw.values()))
    ilim = [p for p in planos if str(p.get("plano", "")).startswith("ilim_")]
    codes = [p["plano"] for p in ilim]
    assert codes == [base, f"{base}_inter", f"{base}_pro"], codes
    assert "ilim_advogado" not in str(r.json())
    assert [p["tabela_mensal"] for p in ilim] == PRECOS
    for p in ilim:
        assert [(c["ciclo"], c["desconto"]) for c in p["ciclos"]] == [("mensal", 0), ("semestral", 10), ("anual", 20)], p["ciclos"]


# ---- pedido: Pró inclui marca+peça; antigo e trimestral recusados
@pytest.fixture(scope="module")
def of_novo():
    return mk_office("novo")


def test_pro_nao_cobra_marca_peca(of_novo):
    r = requests.post(f"{API}/office/billing/orders", json={"plano": "ilim_escritorio_pro", "periodicidade": "mensal", "marca_propria": True, "peca": True}, headers=H(of_novo[1]), timeout=30)
    assert r.status_code == 200, r.text[:300]
    o = r.json()
    CLEAN["orders"].append(o["order_id"])
    cods = [i["codigo"] for i in o["itens"]]
    assert "marca_propria" not in cods and "peca" not in cods, o["itens"]
    assert o["total"] == 229.9, o
    assert db.billing_orders.find_one({"order_id": o["order_id"]})["total"] == 229.9


def test_basico_cobra_marca(of_novo):
    r = requests.post(f"{API}/office/billing/orders", json={"plano": "ilim_escritorio", "periodicidade": "mensal", "marca_propria": True}, headers=H(of_novo[1]), timeout=30)
    assert r.status_code == 200, r.text[:300]
    CLEAN["orders"].append(r.json()["order_id"])
    assert "marca_propria" in [i["codigo"] for i in r.json()["itens"]]


def test_plano_antigo_400(of_novo):
    r = requests.post(f"{API}/office/billing/orders", json={"plano": "ilim_advogado", "periodicidade": "mensal"}, headers=H(of_novo[1]), timeout=30)
    assert r.status_code == 400 and r.json()["detail"] == "plano_fora_de_venda", r.text[:200]


def test_trimestral_400(of_novo):
    r = requests.post(f"{API}/office/billing/orders", json={"plano": "ilim_escritorio", "periodicidade": "trimestral"}, headers=H(of_novo[1]), timeout=30)
    assert r.status_code == 400, r.text[:200]


def test_semestral_preco(of_novo):
    r = requests.post(f"{API}/office/billing/orders", json={"plano": "ilim_escritorio_inter", "periodicidade": "semestral"}, headers=H(of_novo[1]), timeout=30)
    assert r.status_code == 200, r.text[:300]
    CLEAN["orders"].append(r.json()["order_id"])
    assert r.json()["total"] == round(round(149.9 * 0.9, 2) * 6, 2), r.json()


# ---- uso e pacotes de créditos (escritório Básico)
@pytest.fixture(scope="module")
def of_ativo():
    return mk_office("ativo", {"plano": "ilim_escritorio", "ilimitado": True, "status": "ativa", "periodicidade": "mensal",
                               "pago_ate": now() + timedelta(days=20), "created_at": now()})


def test_uso_limite_pacotes(of_ativo):
    r = requests.get(f"{API}/office/uso", headers=H(of_ativo[1]), timeout=30)
    assert r.status_code == 200, r.text[:200]
    j = r.json()
    assert j["limite"] == 21, j
    assert [p["creditos"] for p in j["pacotes"]] == [21, 42, 63], j["pacotes"]


def test_pacote_usos_ok_e_invalido(of_ativo):
    r = requests.post(f"{API}/office/billing/orders", json={"pacote_usos": 21}, headers=H(of_ativo[1]), timeout=30)
    assert r.status_code == 200, r.text[:300]
    CLEAN["orders"].append(r.json()["order_id"])
    assert any(i["tipo"] == "pacote_usos" and i["usos"] == 21 for i in r.json()["itens"])
    r2 = requests.post(f"{API}/office/billing/orders", json={"pacote_usos": 10}, headers=H(of_ativo[1]), timeout=30)
    assert r2.status_code == 400 and r2.json()["detail"] == "pacote_usos_invalido", r2.text[:200]


# ---- /conheca
def test_conheca():
    r = requests.get(f"{API}/conheca", timeout=30)
    assert r.status_code == 200
    h = r.text
    for s in ("Assinatura Básico", "Assinatura Intermediário", "Assinatura Pró", "10% no semestral", "20% no anual", "O que o Aposentei! não faz", "class='eixo'"):
        assert s in h, s
    assert "trimestral" not in h.lower()


# ---- minhas-funções e página do serviço (consumidor TEST_)
@pytest.fixture(scope="module")
def pf():
    uid, tok = mk_user("pf")
    p1 = "TEST_sp188_" + uuid.uuid4().hex[:8]
    p2 = "TEST_sp188_" + uuid.uuid4().hex[:8]
    db.servico_pedidos.insert_one({"pedido_id": p1, "user_id": uid, "slug": "relatorio-caso", "nome": "TEST_ Relatório", "centavos": 2100, "forma": "PIX",
                                   "status": "pago", "paid_at": now(), "created_at": now()})
    db.servico_pedidos.insert_one({"pedido_id": p2, "user_id": uid, "slug": "ilimitado-consumidor", "nome": "TEST_ Assinatura", "centavos": 4990, "forma": "PIX",
                                   "plano": "ilim_consumidor", "periodicidade": "mensal", "status": "pago", "paid_at": now(), "pago_ate": now() + timedelta(days=20), "created_at": now()})
    CLEAN["pedidos"] += [p1, p2]
    return uid, tok


def test_minhas_funcoes_proximo(pf):
    r = requests.get(f"{API}/minhas-funcoes", headers=H(pf[1]), timeout=30)
    assert r.status_code == 200, r.text[:200]
    itens = r.json()["itens"]
    assert itens
    for it in itens:
        p = it["proximo"]
        assert p["total"] == 4 and p["passo"] in (1, 2, 3, 4) and p.get("botao"), it
    rc = next(i for i in itens if i["slug"] == "relatorio-caso")
    assert rc["proximo"]["acao"] == "documentos", rc["proximo"]


def test_minhas_funcoes_cliente_real():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("cliente login")
    t = r.json().get("session_token") or r.json().get("token")
    j = requests.get(f"{API}/minhas-funcoes", headers=H(t), timeout=30).json()
    sem_botao = [(i["slug"], i["proximo"]) for i in j["itens"] if not i["proximo"].get("botao") or i["proximo"].get("total") != 4]
    assert not sem_botao, sem_botao


def test_pagina_servico_pacotes(pf):
    r = requests.get(f"{API}/servicos/relatorio-caso/pagina", headers=H(pf[1]), timeout=30)
    assert r.status_code == 200, r.text[:200]
    pk = r.json()["ilimitado_pacotes"]
    assert len(pk) == 3 and all(p["creditos"] > 0 and p["valor"] > 0 for p in pk), pk


# ---- motores: relatório completo
PLAN = {"objetivo": "valor", "sexo": "m", "nascimento": "10/05/1975", "tempo_anos": "20", "tempo_meses": "0", "media_atual": "4000",
        "valor_desejado": "4500", "forma": "pro_labore", "contribuicao_atual": "3000", "simples": "sim"}


def _motor(adm, slug, dados):
    pre = {x["rid"] for x in db.motor_resultados.find({"slug": slug}, {"rid": 1})}
    r = requests.post(f"{API}/motores/{slug}", json={"dados": dados}, headers=H(adm), timeout=90)
    CLEAN["motor"] += [x["rid"] for x in db.motor_resultados.find({"slug": slug}, {"rid": 1}) if x["rid"] not in pre]
    assert r.status_code == 200, r.text[:300]
    j = r.json()
    res = j.get("resultado", j)
    return [b["titulo"] for b in res.get("blocos") or []]


def test_planejamento_empresario_blocos(adm):
    tit = _motor(adm, "planejamento-empresario", PLAN)
    for t in ("Resumo executivo", "Regras de aposentadoria possíveis", "Se esperar mais para pedir", "Proteção enquanto contribui", "Cronograma"):
        assert t in tit, tit


def test_outro_motor_resumo(adm):
    from test_iter156_motores_servicos import DADOS
    slug = "isencao-ir-doenca-grave"
    tit = _motor(adm, slug, DADOS[slug])
    assert tit and tit[0] == "Resumo do resultado", tit
