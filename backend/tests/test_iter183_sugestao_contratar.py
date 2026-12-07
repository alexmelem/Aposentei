# Iter 183: "Contratar sugestão" em Minhas funções — campos da sugestão e POST /api/servicos/{slug}/pedido em um toque
import os
import uuid
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
CAMPOS = {"slug", "nome", "porque", "resultado", "preco_centavos", "preco_mensal_centavos", "modelo", "gratuito"}


def H(t):
    return {"Authorization": f"Bearer {t}"}


@pytest.fixture(scope="module")
def cli():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"client login failed {r.status_code}")
    t = r.json().get("session_token") or r.json().get("token")
    me = requests.get(f"{API}/auth/me", headers=H(t), timeout=30).json()
    me = me.get("user", me)
    antes = {p["pedido_id"] for p in db.servico_pedidos.find({"user_id": me["user_id"]}, {"pedido_id": 1})}
    rid = "TEST_" + uuid.uuid4().hex[:10]
    db.motor_resultados.insert_one({"rid": rid, "user_id": me["user_id"], "office_id": None, "case_id": None, "slug": "relatorio-caso", "dados": {},
                                    "resultado": {"resumo": [{"rotulo": "TEST_tempo", "valor": "30 anos"}], "achados": [], "roteiro": []},
                                    "em": datetime.now(timezone.utc)})
    yield {"t": t, "uid": me["user_id"], "me": me}
    db.motor_resultados.delete_one({"rid": rid})
    novos = [p["pedido_id"] for p in db.servico_pedidos.find({"user_id": me["user_id"]}, {"pedido_id": 1}) if p["pedido_id"] not in antes]
    if novos:
        db.servico_pedidos.delete_many({"pedido_id": {"$in": novos}})
    print("cleanup: rid", rid, "pedidos", novos)


# Sugestões trazem todos os campos para contratar sem sair da página
def test_sugestoes_campos(cli):
    r = requests.get(f"{API}/minhas-funcoes", headers=H(cli["t"]), timeout=30)
    assert r.status_code == 200, r.text
    sug = r.json()["sugestoes"]
    assert sug, "sem sugestões"
    slugs = [x["slug"] for x in sug]
    assert "simulacao-beneficio" in slugs, slugs
    for x in sug:
        assert CAMPOS <= set(x), (x["slug"], CAMPOS - set(x))
        assert isinstance(x["gratuito"], bool)
        if not x["gratuito"]:
            assert (x["preco_centavos"] or x["preco_mensal_centavos"]), x
    print([(x["slug"], x["modelo"], x["preco_centavos"], x["preco_mensal_centavos"], x["gratuito"]) for x in sug])


# Pedido aguardando pagamento (inserido direto, sem cobrança real) aparece em itens como "Aguardando pagamento" e sai das sugestões
def test_pedido_aguardando_vira_funcao(cli):
    pid = "sp_TEST_" + uuid.uuid4().hex[:8]
    db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": cli["uid"], "slug": "simulacao-beneficio", "nome": "TEST_", "centavos": 100, "forma": "PIX",
                                   "periodicidade": None, "status": "aguardando_pagamento", "invoice_url": "https://example.com/TEST_inv", "created_at": datetime.now(timezone.utc)})
    d = requests.get(f"{API}/minhas-funcoes", headers=H(cli["t"]), timeout=30).json()
    it = next((i for i in d["itens"] if i["slug"] == "simulacao-beneficio"), None)
    assert it and it["status_rotulo"] == "Aguardando pagamento", it
    assert it["proximo"] == {"texto": "Concluir o pagamento para liberar o serviço.", "acao": "pagar", "url": "https://example.com/TEST_inv"}
    assert "simulacao-beneficio" not in [s["slug"] for s in d["sugestoes"]]


# Pedido sem link (provedor fora) deveria ter rótulo/próximo passo próprios — hoje cai em "Contratado" + "Reative o serviço"
def test_pedido_aguardando_link_rotulo(cli):
    pid = "sp_TEST_" + uuid.uuid4().hex[:8]
    db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": cli["uid"], "slug": "guia-contribuicao-atraso", "nome": "TEST_", "centavos": 100, "forma": "PIX",
                                   "periodicidade": None, "status": "aguardando_link", "created_at": datetime.now(timezone.utc)})
    d = requests.get(f"{API}/minhas-funcoes", headers=H(cli["t"]), timeout=30).json()
    it = next((i for i in d["itens"] if i["slug"] == "guia-contribuicao-atraso"), None)
    print("aguardando_link ->", it["status_rotulo"], it["proximo"])
    assert it["status_rotulo"] != "Contratado" and "Reative" not in it["proximo"]["texto"], it


# Contratação real na operadora (ASAAS é PRODUÇÃO neste ambiente): só roda com RUN_ASAAS=1
@pytest.mark.skipif(os.environ.get("RUN_ASAAS") != "1", reason="Asaas key is production; avoid real charges")
def test_contratar_sugestao_e_lista(cli):
    sug = requests.get(f"{API}/minhas-funcoes", headers=H(cli["t"]), timeout=30).json()["sugestoes"]
    x = next((s for s in sug if not s["gratuito"] and s["modelo"] == "avulso"), None)
    if not x:
        pytest.skip("sem sugestão avulsa paga")
    r = requests.post(f"{API}/servicos/{x['slug']}/pedido", headers=H(cli["t"]), json={"forma": "PIX", "periodicidade": "mensal"}, timeout=60)
    assert r.status_code == 200, r.text
    p = r.json()
    print("pedido", p.get("status"), p.get("invoice_url"))
    assert p["slug"] == x["slug"]
    assert p["status"] in ("aguardando_pagamento", "aguardando_link", "pago")
    assert "_id" not in p
    if p["status"] == "aguardando_pagamento":
        assert p.get("invoice_url", "").startswith("http")
    d = requests.get(f"{API}/minhas-funcoes", headers=H(cli["t"]), timeout=30).json()
    it = next((i for i in d["itens"] if i["slug"] == x["slug"]), None)
    assert it, "serviço não apareceu em itens"
    assert x["slug"] not in [s["slug"] for s in d["sugestoes"]]
    if p["status"] == "aguardando_pagamento":
        assert it["status_rotulo"] == "Aguardando pagamento", it
        assert it["proximo"]["acao"] == "pagar" and it["proximo"]["url"] == p["invoice_url"]
        assert it["proximo"]["texto"].startswith("Concluir o pagamento")


# Forma inválida é rejeitada pela validação (urllib: o conftest intercepta requests em /pedido para não cobrar de verdade)
def test_forma_invalida(cli):
    import json as _j
    import urllib.error
    import urllib.request
    req = urllib.request.Request(f"{API}/servicos/simulacao-beneficio/pedido", data=_j.dumps({"forma": "BITCOIN"}).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {cli['t']}", "Content-Type": "application/json", "User-Agent": "python-requests/2.32"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req, timeout=30)
    assert e.value.code == 422


# Slug inexistente -> 404
def test_slug_inexistente(cli):
    r = requests.post(f"{API}/servicos/TEST_nao-existe/pedido", headers=H(cli["t"]), json={"forma": "PIX"}, timeout=30)
    assert r.status_code == 404
    assert r.json()["detail"] == "servico_inexistente"


# Sem token -> 401
def test_sem_token():
    r = requests.post(f"{API}/servicos/simulacao-beneficio/pedido", json={"forma": "PIX"}, timeout=30)
    assert r.status_code in (401, 403)
