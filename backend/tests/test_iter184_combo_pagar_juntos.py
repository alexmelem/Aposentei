# Iter 184: Desconto no Combo (10% no sugerido com origem paga) e Pagar Pendentes juntos (POST /api/servicos/pagar-juntos)
# Nunca cria cobrança real: HTTP só nos caminhos que param antes do Asaas; o caminho feliz roda em processo com _asaas mockado.
import asyncio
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
CRIADOS = {"pedidos": [], "mot": [], "lotes": []}


def H(t):
    return {"Authorization": f"Bearer {t}"}


def now():
    return datetime.now(timezone.utc)


def ped(uid, slug, status, centavos=10000, **kw):
    pid = "TEST_sp_" + uuid.uuid4().hex[:10]
    doc = {"pedido_id": pid, "user_id": uid, "slug": slug, "nome": f"TEST_{slug}", "centavos": centavos, "forma": "BOLETO",
           "periodicidade": None, "status": status, "created_at": now(), **kw}
    db.servico_pedidos.insert_one(doc)
    CRIADOS["pedidos"].append(pid)
    return pid


def limpar_pedidos():
    if CRIADOS["pedidos"]:
        db.servico_pedidos.delete_many({"pedido_id": {"$in": CRIADOS["pedidos"]}})
    CRIADOS["pedidos"].clear()


@pytest.fixture(scope="module")
def cli():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"client login failed {r.status_code}")
    t = r.json().get("session_token") or r.json().get("token")
    me = requests.get(f"{API}/auth/me", headers=H(t), timeout=30).json()
    me = me.get("user", me)
    yield {"t": t, "uid": me["user_id"]}
    limpar_pedidos()
    if CRIADOS["mot"]:
        db.motor_resultados.delete_many({"rid": {"$in": CRIADOS["mot"]}})
    if CRIADOS["lotes"]:
        db.pedido_lotes.delete_many({"lote_id": {"$in": CRIADOS["lotes"]}})


@pytest.fixture(autouse=True)
def _limpa():
    yield
    limpar_pedidos()


def sug(cli):
    r = requests.get(f"{API}/minhas-funcoes", headers=H(cli["t"]), timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j.get("combo_pct") == 10
    return {x["slug"]: x for x in j["sugestoes"]}, j


# Combo: origem relatorio-caso PAGA -> sugestões avulsas trazem 90% do preço
def test_combo_origem_paga(cli):
    ped(cli["uid"], "relatorio-caso", "pago", paid_at=now())
    s, _ = sug(cli)
    assert s, "sem sugestões"
    avulsos = [x for x in s.values() if x["modelo"] == "avulso" and x["preco_centavos"]]
    assert avulsos, s.keys()
    for x in avulsos:
        assert x.get("preco_combo_centavos") == int(round(x["preco_centavos"] * 0.9)), x
        assert x.get("combo_pct") == 10 and x.get("combo_de"), x
    for x in s.values():
        if x["modelo"] != "avulso":
            assert "preco_combo_centavos" not in x, x
    print([(x["slug"], x["preco_centavos"], x.get("preco_combo_centavos"), x.get("combo_de")) for x in s.values()])


# Combo: origem só aguardando pagamento (liberada por motor) e pedido isento NÃO dão desconto
def test_combo_sem_desconto_aguardando_e_isento(cli):
    rid = "TEST_" + uuid.uuid4().hex[:10]
    db.motor_resultados.insert_one({"rid": rid, "user_id": cli["uid"], "office_id": None, "slug": "relatorio-caso", "dados": {},
                                    "resultado": {"resumo": []}, "em": now()})
    CRIADOS["mot"].append(rid)
    ped(cli["uid"], "relatorio-caso", "aguardando_pagamento")
    s, _ = sug(cli)
    assert s, "sem sugestões"
    assert all("preco_combo_centavos" not in x for x in s.values()), s
    ped(cli["uid"], "relatorio-caso", "pago", isento=True)
    s, _ = sug(cli)
    assert all("preco_combo_centavos" not in x for x in s.values()), "isento não deveria dar combo"
    db.motor_resultados.delete_one({"rid": rid})


# Itens: pendente_centavos só para avulso aguardando pagamento
def test_itens_pendente_centavos(cli):
    a = ped(cli["uid"], "simulacao-beneficio", "aguardando_pagamento", 4990)
    _, j = sug(cli)
    it = {x["slug"]: x for x in j["itens"]}
    assert it["simulacao-beneficio"]["pendente_centavos"] == 4990
    assert it["simulacao-beneficio"]["pedido_id"] == a


# Pagar juntos: validações PJ-01 (sem tocar no Asaas)
def test_pagar_juntos_validacoes(cli):
    uid = cli["uid"]
    a = ped(uid, "simulacao-beneficio", "aguardando_pagamento", 4990)
    pago = ped(uid, "relatorio-caso", "pago")
    assin = ped(uid, "acompanhamento-x", "aguardando_pagamento", periodicidade="mensal")
    outro = ped("TEST_outro_user", "guia-contribuicao-atraso", "aguardando_pagamento")
    url = f"{API}/servicos/pagar-juntos"
    casos = {"um_id": [a], "outro_user": [a, outro], "pago": [a, pago], "assinatura": [a, assin], "inexistente": [a, "TEST_nao_existe"], "duplicado": [a, a]}
    res = {}
    for k, ids in casos.items():
        r = requests.post(url, json={"pedido_ids": ids, "forma": "BOLETO"}, headers=H(cli["t"]), timeout=30)
        d = r.json().get("detail")
        res[k] = (r.status_code, d.get("codigo") if isinstance(d, dict) else d)
    print(res)
    assert all(v[0] == 422 for v in res.values()), res
    assert all(v[1] == "PJ-01" for k, v in res.items() if k != "um_id"), res
    r = requests.post(url, json={"pedido_ids": [a, outro], "forma": "XPTO"}, headers=H(cli["t"]), timeout=30)
    assert r.status_code == 422
    r = requests.post(url, json={"pedido_ids": [a, outro]}, timeout=30)
    assert r.status_code in (401, 403)
    assert db.servico_pedidos.find_one({"pedido_id": a})["status"] == "aguardando_pagamento"


# Em processo com _asaas mockado: pagar juntos (sucesso + recusa), _servico_on_paid do lote e servico_pedido com combo/oferta
def test_em_processo_mock_asaas(cli, monkeypatch):
    import server
    uid = cli["uid"]
    chamadas = []
    modo = {"falha": None}

    async def fake_asaas(method, path, body=None, *a, **k):
        chamadas.append((method, path, body))
        if modo["falha"] and method == "POST":
            from fastapi import HTTPException
            raise HTTPException(status_code=502, detail=modo["falha"])
        return {"id": "TEST_pay_" + uuid.uuid4().hex[:8], "invoiceUrl": "https://example.com/TEST_inv"}

    async def fake_cust(u):
        return "TEST_cus"

    async def noop(*a, **k):
        return None

    monkeypatch.setattr(server, "_asaas", fake_asaas)
    monkeypatch.setattr(server, "_asaas_customer", fake_cust)
    monkeypatch.setattr(server, "_drive_recibo_pagamento", noop)
    monkeypatch.setattr(server, "_notify", noop)

    async def run():
        user = await server.db.users.find_one({"user_id": uid}, {"_id": 0})
        a = ped(uid, "simulacao-beneficio", "aguardando_pagamento", 4990, payment_id="TEST_old_a")
        b = ped(uid, "guia-contribuicao-atraso", "aguardando_pagamento", 2990, payment_id="TEST_old_b")
        # recusa da operadora -> PG-01 / PG-02
        modo["falha"] = "erro generico"
        try:
            await server.servicos_pagar_juntos(server.PagarJuntosIn(pedido_ids=[a, b], forma="BOLETO"), user=user)
            assert False, "deveria recusar"
        except server.HTTPException as e:
            assert e.status_code == 422 and e.detail["codigo"] == "PG-01", e.detail
        modo["falha"] = "Não há chave Pix cadastrada"
        try:
            await server.servicos_pagar_juntos(server.PagarJuntosIn(pedido_ids=[a, b], forma="PIX"), user=user)
            assert False, "deveria recusar"
        except server.HTTPException as e:
            assert e.status_code == 422 and e.detail["codigo"] == "PG-02", e.detail
        assert (await server.db.servico_pedidos.find_one({"pedido_id": a}))["payment_id"] == "TEST_old_a"
        modo["falha"] = None
        chamadas.clear()
        out = await server.servicos_pagar_juntos(server.PagarJuntosIn(pedido_ids=[a, b], forma="BOLETO"), user=user)
        CRIADOS["lotes"].append(out["lote_id"])
        assert out["centavos"] == 4990 + 2990, out
        posts = [c for c in chamadas if c[0] == "POST"]
        assert len(posts) == 1 and posts[0][2]["value"] == 79.8 and posts[0][2]["externalReference"] == f"lote:{out['lote_id']}", posts
        dels = sorted(c[1] for c in chamadas if c[0] == "DELETE")
        assert dels == ["/payments/TEST_old_a", "/payments/TEST_old_b"], dels
        pa, pb = [await server.db.servico_pedidos.find_one({"pedido_id": x}) for x in (a, b)]
        assert pa["payment_id"] == pb["payment_id"] and pa["payment_id"].startswith("TEST_pay_")
        assert pa["lote_id"] == pb["lote_id"] == out["lote_id"]
        lote = await server.db.pedido_lotes.find_one({"lote_id": out["lote_id"]})
        assert lote and set(lote["pedido_ids"]) == {a, b} and lote["centavos"] == 7980 and lote["payment_id"] == pa["payment_id"]
        # webhook pago -> libera todos do lote
        await server._servico_on_paid({"id": pa["payment_id"]})
        pa, pb = [await server.db.servico_pedidos.find_one({"pedido_id": x}) for x in (a, b)]
        assert pa["status"] == "pago" and pb["status"] == "pago", (pa["status"], pb["status"])
        # combo no servico_pedido: origem relatorio-caso paga -> simulacao-beneficio com 10% off
        limpar_pedidos()
        ped(uid, "relatorio-caso", "pago")
        monkeypatch.setattr(server, "_ofertas", lambda u: asyncio.sleep(0, result={}))  # a conta real tem oferta de diagnostico-caso
        item = next(i for i in server._cat.vitrine(server._cob.CATALOGO) if i["slug"] == "simulacao-beneficio")
        doc = await server.servico_pedido("simulacao-beneficio", server.ServicoPedidoIn(forma="BOLETO"), user=user)
        CRIADOS["pedidos"].append(doc["pedido_id"])
        print("DOC1", {k: doc.get(k) for k in ("centavos", "combo", "oferta_especial", "desconto_pct", "status")}, item["preco_centavos"], item.get("modelo"),
              await server._ofertas(uid), await server._combo_origem(uid, "simulacao-beneficio"))
        assert doc.get("combo") == {"origem": "relatorio-caso", "desconto_pct": 10}, doc
        assert doc["centavos"] == int(round(item["preco_centavos"] * 0.9)), (doc["centavos"], item["preco_centavos"])
        assert not doc.get("oferta_especial")
        # oferta especial + combo: não soma
        await server.db.servico_pedidos.delete_one({"pedido_id": doc["pedido_id"]})

        async def fake_ofertas(u):
            return {"simulacao-beneficio": "relatorio-caso"}
        monkeypatch.setattr(server, "_ofertas", fake_ofertas)
        doc2 = await server.servico_pedido("simulacao-beneficio", server.ServicoPedidoIn(forma="BOLETO"), user=user)
        CRIADOS["pedidos"].append(doc2["pedido_id"])
        assert doc2["centavos"] == int(round(item["preco_centavos"] * 0.9)), "descontos somados!"
        assert bool(doc2.get("combo")) != bool(doc2.get("oferta_especial")), doc2
        # sem origem paga -> preço cheio
        limpar_pedidos()
        monkeypatch.setattr(server, "_ofertas", lambda u: asyncio.sleep(0, result={}))
        ped(uid, "relatorio-caso", "aguardando_pagamento")
        doc3 = await server.servico_pedido("simulacao-beneficio", server.ServicoPedidoIn(forma="BOLETO"), user=user)
        CRIADOS["pedidos"].append(doc3["pedido_id"])
        assert doc3["centavos"] == item["preco_centavos"] and not doc3.get("combo"), doc3
        print("ok in-process", out, doc["centavos"], doc2.get("combo"), doc2.get("oferta_especial"), doc3["centavos"])

    asyncio.run(run())
