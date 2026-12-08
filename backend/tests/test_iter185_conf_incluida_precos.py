"""Iter185: conferência incluída no serviço pago (sem cobrança dupla), 'enviados' na página do serviço, CPF na hora (422),
preço da assinatura em /api/conheca e preços iguais entre catálogo/página/conheca.
Usa um usuário TEST_ criado aqui (JWT assinado com JWT_SECRET) para não mexer na triagem da conta teste. Apaga tudo ao final."""
import os
import re
import time
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SLUGS_CONF = ("relatorio-caso", "relatorio-caso-especial", "revisao-beneficio", "pagamento-nao-recebido")


def _mes():
    b = datetime.now(timezone.utc) - timedelta(hours=3)
    return datetime(b.year, b.month, 1, 3, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def tu():
    uid = "TEST_u185_" + uuid.uuid4().hex[:8]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_ Iter185", "role": "user", "created_at": datetime.now(timezone.utc)})
    now = int(datetime.now(timezone.utc).timestamp()) - 5
    tok = jwt.encode({"sub": uid, "iat": now, "exp": now + 3600}, os.environ["JWT_SECRET"], algorithm=os.environ.get("JWT_ALG", "HS256"))
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    st = {"uid": uid, "s": s, "pedidos": [], "docs": [], "confs": []}
    yield st
    time.sleep(2)
    for c in ("servico_pedidos", "documents", "conferences", "credit_ledger", "ilim_pf_usos", "notifications", "motor_resultados", "triages"):
        db[c].delete_many({"user_id": uid})
    db.users.delete_one({"user_id": uid})


def _credits(tu):
    r = tu["s"].get(f"{BASE}/api/credits")
    assert r.status_code == 200, r.text
    return r.json()


# --- Créditos: campo 'incluidas'
def test_incluidas_zero_sem_pedido(tu):
    d = _credits(tu)
    assert d["incluidas"] == 0 and d["balance"] == 0


# --- Conferência: sem CNIS lido -> 400 sem_cnis_ppp
def test_conference_sem_cnis(tu):
    r = tu["s"].post(f"{BASE}/api/conference")
    assert r.status_code == 400 and r.json()["detail"] == "sem_cnis_ppp"


def test_conference_sem_pedido_sem_credito_402(tu):
    did = "TEST_doc185_" + uuid.uuid4().hex[:6]
    db.documents.insert_one({"doc_id": did, "user_id": tu["uid"], "kind": "cnis", "filename": "TEST_cnis.pdf", "deleted_at": None,
                             "analysis": "CNIS de teste: vínculo Empresa X 01/2000 a 12/2010.", "created_at": datetime.now(timezone.utc)})
    tu["docs"].append(did)
    r = tu["s"].post(f"{BASE}/api/conference")
    assert r.status_code == 402 and r.json()["detail"] == "sem_creditos", r.text


# --- Página do serviço: 'enviados'
def test_pagina_enviados(tu):
    r = tu["s"].get(f"{BASE}/api/servicos/relatorio-caso/pagina")
    assert r.status_code == 200
    d = r.json()
    assert isinstance(d["enviados"], list) and "cnis" in d["enviados"]
    cnis = [e for e in d["exigencias"] if e["kind"] == "cnis"]
    assert cnis and cnis[0]["enviado"] is True
    assert d["liberado"] is False


@pytest.mark.parametrize("slug", SLUGS_CONF)
def test_incluidas_dois_por_slug(tu, slug):
    pid = "TEST_sp185_" + uuid.uuid4().hex[:6]
    db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": tu["uid"], "slug": slug, "status": "pago", "centavos": 100, "created_at": datetime.now(timezone.utc)})
    try:
        assert _credits(tu)["incluidas"] == 2
    finally:
        db.servico_pedidos.delete_one({"pedido_id": pid})


def test_incluidas_ignora_outro_slug_e_aguardando(tu):
    ids = []
    for slug, st in (("recurso-negativa", "pago"), ("relatorio-caso", "aguardando_pagamento")):
        pid = "TEST_sp185_" + uuid.uuid4().hex[:6]
        ids.append(pid)
        db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": tu["uid"], "slug": slug, "status": st, "created_at": datetime.now(timezone.utc)})
    try:
        assert _credits(tu)["incluidas"] == 0
    finally:
        db.servico_pedidos.delete_many({"pedido_id": {"$in": ids}})


def test_incluidas_assinatura_uso_mes(tu):
    db.ilim_pf_usos.insert_one({"user_id": tu["uid"], "slug": "relatorio-caso", "mes": _mes(), "creditos": 1, "at": datetime.now(timezone.utc), "TEST_": True})
    try:
        assert _credits(tu)["incluidas"] == 2
    finally:
        db.ilim_pf_usos.delete_many({"user_id": tu["uid"]})


# --- Conferência com pedido pago: não debita crédito, incrementa conferencias_usadas, limite 2
def test_conference_pedido_pago_nao_cobra(tu):
    pid = "TEST_sp185_" + uuid.uuid4().hex[:6]
    db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": tu["uid"], "slug": "relatorio-caso", "status": "pago", "centavos": 100, "created_at": datetime.now(timezone.utc)})
    db.users.update_one({"user_id": tu["uid"]}, {"$set": {"ai_credits": 1}})
    usados = []
    for _ in range(2):
        r = tu["s"].post(f"{BASE}/api/conference")
        assert r.status_code == 202, r.text
        tu["confs"].append(r.json()["conf_id"])
        usados.append(int(db.servico_pedidos.find_one({"pedido_id": pid})["conferencias_usadas"]))
        assert db.users.find_one({"user_id": tu["uid"]})["ai_credits"] == 1  # crédito avulso intocado
    assert usados == [1, 2]
    assert _credits(tu)["incluidas"] == 0
    # 3ª: pedido esgotado -> usa o crédito avulso (comportamento esperado)
    r = tu["s"].post(f"{BASE}/api/conference")
    assert r.status_code == 202
    tu["confs"].append(r.json()["conf_id"])
    assert db.users.find_one({"user_id": tu["uid"]})["ai_credits"] == 0
    assert int(db.servico_pedidos.find_one({"pedido_id": pid})["conferencias_usadas"]) == 2
    r = tu["s"].post(f"{BASE}/api/conference")
    assert r.status_code == 402 and r.json()["detail"] == "sem_creditos"


# --- CPF na hora: pedido sem CPF -> 422 cpf_obrigatorio (sem chamar Asaas)
def test_pedido_sem_cpf_422(tu):
    r = tu["s"].post(f"{BASE}/api/servicos/relatorio-caso/pedido", json={"forma": "PIX", "periodicidade": "mensal"})
    assert r.status_code == 422 and r.json()["detail"] == "cpf_obrigatorio", r.text
    assert db.servico_pedidos.count_documents({"user_id": tu["uid"], "status": "aguardando_pagamento"}) == 0


def test_profile_cpf_invalido(tu):
    r = tu["s"].put(f"{BASE}/api/profile", json={"cpf": "123"})
    assert r.status_code == 400 and r.json()["detail"] == "cpf_invalido"


def test_profile_cpf_em_uso(tu):
    r = tu["s"].put(f"{BASE}/api/profile", json={"cpf": "998.569.829-01"})
    assert r.status_code == 409 and r.json()["detail"] == "cpf_em_uso"


# --- Preços: assinatura e serviços iguais em todas as fontes
def test_conheca_preco_assinatura():
    ilim = requests.get(f"{BASE}/api/consumidor/ilimitado").json()
    m = min(p["tabela_mensal"] for p in ilim["planos"])
    assert abs(m - 49.90) < 0.001
    html = requests.get(f"{BASE}/api/conheca").text
    assert "R$ 49,90" in html and "por mês para usar todos os serviços pagos" in html
    assert "99,90" not in html


def test_precos_iguais_catalogo_pagina_conheca(tu):
    cat = requests.get(f"{BASE}/api/catalogo", params={"perfil": "consumidor"}).json()["itens"]
    html = requests.get(f"{BASE}/api/conheca").text
    diffs = []
    for it in cat:
        p = tu["s"].get(f"{BASE}/api/servicos/{it['slug']}/pagina")
        if p.status_code != 200:
            diffs.append((it["slug"], "pagina", p.status_code))
            continue
        pi = p.json()["item"]
        for k in ("preco_centavos", "preco_mensal_centavos", "preco_anual_centavos"):
            if (it.get(k) or 0) != (pi.get(k) or 0):
                diffs.append((it["slug"], k, it.get(k), pi.get(k)))
        c = it.get("preco_centavos")
        if c and it.get("nome") and it["nome"] in html:
            brl = f"R$ {c // 100},{c % 100:02d}".replace(",00", "")
            seg = html[html.index(it["nome"]): html.index(it["nome"]) + 1500]
            if brl not in seg and f"R$ {c // 100},{c % 100:02d}" not in seg:
                diffs.append((it["slug"], "conheca", brl))
    assert not diffs, diffs
