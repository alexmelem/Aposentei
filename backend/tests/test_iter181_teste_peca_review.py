"""Iter181 (review): link de teste grátis 24 h (admin/público/ativação/expiração) e adicional de peça judicial R$ 60 no Recorrente jurídico."""
import asyncio
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_iter173_folha import BASE, _office, seed  # noqa: E402

S = {"tokens": []}


def _run(coro_fn):
    """Roda uma função do backend com um cliente motor próprio (sem tocar no servidor)."""
    from motor.motor_asyncio import AsyncIOMotorClient

    async def go():
        cli = AsyncIOMotorClient(os.environ["MONGO_URL"])
        try:
            return await coro_fn(cli[os.environ["DB_NAME"]])
        finally:
            cli.close()
    return asyncio.run(go())


def _hx(k):
    return {**S[k]["h"], "X-Office-Id": S[k]["oid"]}


def _link(perfil, nome="TEST_ review181"):
    r = requests.post(f"{BASE}/admin/teste-links", json={"perfil": perfil, "nome": nome}, headers=S["adm"], timeout=30)
    assert r.status_code == 200, r.text
    S["tokens"].append(r.json()["token"])
    return r.json()


@pytest.fixture(scope="module", autouse=True)
def setup():
    from dotenv import load_dotenv
    load_dotenv("/app/backend/.env")
    from server import make_jwt
    for k in ("esc", "esc2", "c", "c2"):
        S[k] = _office("contabil" if k.startswith("c") else "escritorio")
        seed.db.subscriptions.delete_many({"office_id": S[k]["oid"]})
    adm = seed.db.users.find_one({"email": "equipe@inssfacil.com"}, {"_id": 0, "user_id": 1})
    S["adm"] = {"Authorization": f"Bearer {make_jwt(adm['user_id'])}"}
    yield
    for k in ("esc", "esc2", "c", "c2"):
        seed.db.billing_orders.delete_many({"office_id": S[k]["oid"]})
        seed.db.invoice_lines.delete_many({"office_id": S[k]["oid"]})
        seed.apagar(S[k]["uid"], [S[k]["oid"]])
    for t in S["tokens"]:
        seed.db.teste_links.delete_one({"token": t})


# Admin: validação e permissões
def test_admin_validacao_e_permissao():
    assert requests.post(f"{BASE}/admin/teste-links", json={"perfil": "consumidor"}, headers=S["adm"], timeout=30).status_code == 422
    assert requests.post(f"{BASE}/admin/teste-links", json={"perfil": "escritorio", "email": "invalido"}, headers=S["adm"], timeout=30).status_code == 422
    assert requests.post(f"{BASE}/admin/teste-links", json={"perfil": "escritorio"}, timeout=30).status_code == 401
    assert requests.post(f"{BASE}/admin/teste-links", json={"perfil": "escritorio"}, headers=S["c"]["h"], timeout=30).status_code == 403
    assert requests.get(f"{BASE}/admin/teste-links", headers=S["c"]["h"], timeout=30).status_code == 403


def test_admin_criar_e_listar():
    d = _link("contabil")
    assert d["enviado"] is False and d["url"].endswith(f"/teste/{d['token']}") and d["url"].startswith("http"), d
    rows = requests.get(f"{BASE}/admin/teste-links", headers=S["adm"], timeout=30).json()["links"]
    row = next(x for x in rows if x["token"] == d["token"])
    assert row["perfil"] == "contabil" and row["usado_em"] is None and row["url"] == d["url"] and "_id" not in row


# Público
def test_publico_ver():
    d = _link("empresa")
    r = requests.get(f"{BASE}/teste/{d['token']}", timeout=30)
    assert r.status_code == 200 and r.json() == {"perfil": "empresa", "perfil_nome": "empresa", "nome": "TEST_ review181", "usado": False, "vencido": False, "horas": 24}
    assert requests.get(f"{BASE}/teste/naoexiste123", timeout=30).status_code == 404
    assert requests.post(f"{BASE}/teste/{d['token']}/ativar", timeout=30).status_code == 401


def test_ativar_regras():
    d = _link("contabil")
    # iter182: o perfil escolhido vale (qualquer espaço profissional); sem nenhum espaço -> crie_o_espaco
    from server import make_jwt
    import uuid as _u
    uid = f"user_TEST{_u.uuid4().hex[:8]}"
    seed.db.users.insert_one({"user_id": uid, "name": "TEST_ sem espaco", "role": "user"})
    r = requests.post(f"{BASE}/teste/{d['token']}/ativar", headers={"Authorization": f"Bearer {make_jwt(uid)}"}, timeout=30)
    seed.db.users.delete_one({"user_id": uid})
    assert r.status_code == 409 and r.json()["detail"] == "crie_o_espaco"
    # assinante pago recusado, link continua livre
    seed.db.subscriptions.insert_one({"office_id": S["c2"]["oid"], "status": "ativa", "ilimitado": True, "plano": "ilim_contador", "periodicidade": "mensal",
                                      "pago_ate": datetime.now(timezone.utc) + timedelta(days=20)})
    r = requests.post(f"{BASE}/teste/{d['token']}/ativar", headers=S["c2"]["h"], timeout=30)
    assert r.status_code == 409 and r.json()["detail"] == "ja_assinante"
    assert requests.get(f"{BASE}/teste/{d['token']}", timeout=30).json()["usado"] is False
    # vencido
    v = _link("contabil")
    seed.db.teste_links.update_one({"token": v["token"]}, {"$set": {"valido_ate": datetime.now(timezone.utc) - timedelta(minutes=1)}})
    assert requests.get(f"{BASE}/teste/{v['token']}", timeout=30).json()["vencido"] is True
    r = requests.post(f"{BASE}/teste/{v['token']}/ativar", headers=S["c"]["h"], timeout=30)
    assert r.status_code == 410 and r.json()["detail"] == "link_vencido"


def test_ativar_ok_contabil():
    d = _link("contabil")
    r = requests.post(f"{BASE}/teste/{d['token']}/ativar", headers=S["c"]["h"], timeout=30)
    assert r.status_code == 200 and r.json()["office_id"] == S["c"]["oid"], r.text
    sub = seed.db.subscriptions.find_one({"office_id": S["c"]["oid"]})
    pa = sub["pago_ate"].replace(tzinfo=timezone.utc)
    assert abs((pa - datetime.now(timezone.utc)) - timedelta(hours=24)) < timedelta(minutes=5)
    assert sub["plano"] == "ilim_contador" and sub["status"] == "ativa" and sub["ilimitado"] and sub["teste_24h"] and sub["folha"]["ativa"] and not sub["peca"]["ativa"]  # peça só no jurídico
    assert requests.get(f"{BASE}/teste/{d['token']}", timeout=30).json()["usado"] is True
    rows = requests.get(f"{BASE}/admin/teste-links", headers=S["adm"], timeout=30).json()["links"]
    assert next(x for x in rows if x["token"] == d["token"])["office_id"] == S["c"]["oid"]
    # outro usuário com o mesmo link
    r = requests.post(f"{BASE}/teste/{d['token']}/ativar", headers=S["c2"]["h"], timeout=30)
    assert r.status_code == 409 and r.json()["detail"] == "link_usado"


def test_expirar_desliga():
    seed.db.subscriptions.update_one({"office_id": S["c"]["oid"]}, {"$set": {"pago_ate": datetime.now(timezone.utc) - timedelta(minutes=1)}})
    import server

    async def f(db):
        old = server.db
        server.db = db
        try:
            await server._testes_expirar()
        finally:
            server.db = old
    _run(f)
    sub = seed.db.subscriptions.find_one({"office_id": S["c"]["oid"]})
    assert sub["status"] == "expirada" and sub["ilimitado"] is False and sub["folha"]["ativa"] is False and sub["peca"]["ativa"] is False


def test_compra_apos_teste_limpa_flag():
    """Depois do teste, o cliente compra o Recorrente: a assinatura paga não pode continuar marcada como teste_24h."""
    r = requests.post(f"{BASE}/office/billing/orders", json={"plano": "ilim_contador", "periodicidade": "mensal"}, headers=_hx("c"), timeout=60)
    assert r.status_code == 200, r.text
    import cobranca as _cob
    _run(lambda db: _cob.pagar_pedido(db, r.json()["order_id"]))
    sub = seed.db.subscriptions.find_one({"office_id": S["c"]["oid"]})
    assert sub["status"] == "ativa" and sub["ilimitado"] is True
    assert not sub.get("teste_24h"), "BUG: teste_24h continua True depois de pagar -> ciclo_cobranca não renova e _testes_expirar derruba o plano pago"


# Adicional de peça judicial
def test_peca_pedido_regras():
    assert requests.post(f"{BASE}/office/billing/orders", json={"peca": True}, headers=_hx("esc"), timeout=30).json().get("detail") == "peca_exige_recorrente"
    assert requests.post(f"{BASE}/office/billing/orders", json={"peca": True}, headers=_hx("c2"), timeout=30).json().get("detail") == "peca_so_juridico"
    b = requests.get(f"{BASE}/office/billing", headers=_hx("c2"), timeout=30).json()
    assert b["catalogo"]["peca"] is None
    seed.db.subscriptions.insert_one({"office_id": S["esc"]["oid"], "status": "ativa", "ilimitado": True, "plano": "ilim_escritorio", "periodicidade": "mensal",
                                      "pago_ate": datetime.now(timezone.utc) + timedelta(days=20)})
    for path in ("pecas", "pecas/questionario"):
        r = requests.post(f"{BASE}/office/cases/xyz/{path}", json={"slug": "recurso-indeferimento"}, headers=_hx("esc"), timeout=30)
        assert r.status_code == 402 and r.json()["detail"] == "peca_adicional", (path, r.text)
    r = requests.post(f"{BASE}/office/billing/orders", json={"peca": True}, headers=_hx("esc"), timeout=60)
    assert r.status_code == 200, r.text
    o = r.json()
    assert o["total"] == 60.0 and [i["codigo"] for i in o["itens"]] == ["peca"], o
    import cobranca as _cob
    _run(lambda db: _cob.pagar_pedido(db, o["order_id"]))
    sub = seed.db.subscriptions.find_one({"office_id": S["esc"]["oid"]})
    assert sub["peca"]["ativa"] is True and sub.get("adicionais_pago_ate")
    assert requests.post(f"{BASE}/office/billing/orders", json={"peca": True}, headers=_hx("esc"), timeout=30).json().get("detail") == "peca_ja_ativa"
    r = requests.post(f"{BASE}/office/cases/xyz/pecas/questionario", json={"slug": "recurso-indeferimento"}, headers=_hx("esc"), timeout=30)
    assert r.status_code != 402, r.text


def test_plano_com_peca_junto():
    r = requests.post(f"{BASE}/office/billing/orders", json={"plano": "ilim_escritorio", "periodicidade": "mensal", "peca": True}, headers=_hx("esc2"), timeout=60)
    assert r.status_code == 200, r.text
    cods = [i["codigo"] for i in r.json()["itens"]]
    assert "peca" in cods and "ilim_escritorio" in cods, cods
    b = requests.get(f"{BASE}/office/billing", headers=_hx("esc2"), timeout=30).json()
    assert b["catalogo"]["peca"] == 60.0
