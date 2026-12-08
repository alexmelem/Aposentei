# Iter189: retestes da 188 (/conheca, ilimitado trimestral, minhas-funções aguardando_link) e o motor planejamento-empresario
# (objetivo, periodicidade_pag, orcamento, simulação de pagamento). Só dados TEST_ criados direto no banco; apaga por id no fim.
import os
import re
import uuid
from datetime import datetime, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
CLEAN = {"users": [], "pedidos": [], "motor": []}
SLUG = "planejamento-empresario"


def now():
    return datetime.now(timezone.utc)


def H(t):
    return {"Authorization": f"Bearer {t}"}


def mk_user(tag):
    uid = f"TEST_u189{tag}_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_ It189 {tag}", "role": "user", "perfil_inicial": "consumidor",
                         "terms_accepted_at": now(), "created_at": now()})
    CLEAN["users"].append(uid)
    t = int(now().timestamp()) - 5
    return uid, jwt.encode({"sub": uid, "iat": t, "exp": t + 3600}, os.environ["JWT_SECRET"], algorithm="HS256")


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for p in CLEAN["pedidos"]:
        db.servico_pedidos.delete_one({"pedido_id": p})
    for r in CLEAN["motor"]:
        db.motor_resultados.delete_one({"rid": r})
    for uid in CLEAN["users"]:
        db.servico_pedidos.delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid})


@pytest.fixture(scope="module")
def adm():
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"admin login {r.status_code}")
    return r.json().get("session_token") or r.json().get("token")


# ---- retestes da 188
def test_conheca_faq_sem_trimestral_nem_recebe_direto():
    r = requests.get(f"{API}/conheca", timeout=30)
    assert r.status_code == 200
    h = r.text.lower()
    assert "trimestral" not in h
    assert "recebe direto pelo app" not in h


def test_ilimitado_trimestral_422():
    _, tok = mk_user("tri")
    r = requests.post(f"{API}/consumidor/ilimitado/pedido", json={"plano": "ilim_consumidor", "ciclo": "trimestral", "forma": "PIX"}, headers=H(tok), timeout=30)
    assert r.status_code == 422, r.text[:300]


def test_minhas_funcoes_aguardando_link_botao():
    uid, tok = mk_user("link")
    p = "TEST_sp189_" + uuid.uuid4().hex[:8]
    db.servico_pedidos.insert_one({"pedido_id": p, "user_id": uid, "slug": "relatorio-caso", "nome": "TEST_ Relatório", "centavos": 2100, "forma": "PIX",
                                   "status": "aguardando_link", "created_at": now()})
    CLEAN["pedidos"].append(p)
    r = requests.get(f"{API}/minhas-funcoes", headers=H(tok), timeout=30)
    assert r.status_code == 200, r.text[:200]
    it = next(i for i in r.json()["itens"] if i["slug"] == "relatorio-caso")
    assert it["proximo"].get("botao") == "Ver o serviço", it["proximo"]


# ---- motor planejamento-empresario
def test_esquema_campos(adm):
    r = requests.get(f"{API}/motores/{SLUG}/esquema", headers=H(adm), timeout=30)
    assert r.status_code == 200, r.text[:200]
    campos = {c["id"]: c for c in r.json()["campos"]}
    assert {o["v"] for o in campos["objetivo"]["opcoes"]} == {"meta", "maior", "custo", "cedo"}
    assert [o["v"] for o in campos["periodicidade_pag"]["opcoes"]] == ["mensal", "trimestral", "semestral"]
    assert "orcamento" in campos and campos["orcamento"]["tipo"] == "moeda"


BASE = {"sexo": "m", "nascimento": "10/05/1975", "tempo_anos": "20", "tempo_meses": "0", "media_atual": "4000",
        "forma": "pro_labore", "contribuicao_atual": "3000", "simples": "sim"}


def _run(adm, dados):
    pre = {x["rid"] for x in db.motor_resultados.find({"slug": SLUG}, {"rid": 1})}
    r = requests.post(f"{API}/motores/{SLUG}", json={"dados": dados}, headers=H(adm), timeout=90)
    CLEAN["motor"] += [x["rid"] for x in db.motor_resultados.find({"slug": SLUG}, {"rid": 1}) if x["rid"] not in pre]
    return r


def _pag(r):
    j = r.json()
    res = j.get("resultado", j)
    return next((b for b in res.get("blocos") or [] if b["titulo"].startswith("Simulação de pagamento")), None), res


def test_meta_trimestral_orcamento(adm):
    r = _run(adm, {**BASE, "objetivo": "meta", "valor_desejado": "4500", "periodicidade_pag": "trimestral", "orcamento": "1000"})
    assert r.status_code == 200, r.text[:300]
    b, _ = _pag(r)
    assert b and b["titulo"] == "Simulação de pagamento (trimestral)", b
    rot = [i["rotulo"] for i in b["itens"]]
    assert rot[0].startswith("Menor custo") and rot[1].startswith("Maior valor"), rot
    assert any(x.startswith("Objetivo de") for x in rot) and any(x.startswith("Orçamento de") for x in rot), rot
    assert "Qualidade de segurado" in rot and "Atenção" in rot, rot
    assert all("a cada 3 meses" in i["valor"] for i in b["itens"][:4]), b["itens"][:4]


def test_maior_sem_valor_desejado(adm):
    r = _run(adm, {**BASE, "objetivo": "maior", "periodicidade_pag": "semestral"})
    assert r.status_code == 200, r.text[:300]
    b, _ = _pag(r)
    rot = [i["rotulo"] for i in b["itens"]]
    assert b["titulo"] == "Simulação de pagamento (semestral)"
    assert not any(x.startswith("Objetivo de") for x in rot), rot
    assert not any(x.startswith("Orçamento") for x in rot), rot
    assert "a cada 6 meses" in b["itens"][0]["valor"]


def test_custo_mensal_sem_atencao(adm):
    r = _run(adm, {**BASE, "objetivo": "custo", "periodicidade_pag": "mensal"})
    assert r.status_code == 200, r.text[:300]
    b, _ = _pag(r)
    rot = [i["rotulo"] for i in b["itens"]]
    assert b["titulo"] == "Simulação de pagamento (mensal)" and "Atenção" not in rot and "Qualidade de segurado" in rot, rot


def test_meta_sem_valor_recusado(adm):
    r = _run(adm, {**BASE, "objetivo": "meta"})
    assert r.status_code in (400, 422), r.text[:300]
    assert "valor que deseja receber" in r.text


def test_meta_limitada_ao_teto(adm):
    r = _run(adm, {**BASE, "objetivo": "meta", "valor_desejado": "50000", "periodicidade_pag": "trimestral"})
    assert r.status_code == 200, r.text[:300]
    b, res = _pag(r)
    obj = next(i for i in b["itens"] if i["rotulo"].startswith("Objetivo de"))
    teto = next(i for i in b["itens"] if i["rotulo"].startswith("Maior valor"))
    base_teto = re.search(r"base (R\$ [\d\.,]+)", teto["valor"]).group(1)
    assert base_teto in obj["rotulo"], (obj, base_teto)
    assert "50.000" not in str(res), "meta acima do teto aparece no resultado"
