# iter385: cobrança v13 — créditos avulsos (5..1000 com desconto), Volume/PF fora da venda, AD-01, adicionais, gates folha/peças/IA
import asyncio
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
import requests
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cobranca as _cob  # noqa: E402

DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ESPERADO = {5: 25.0, 10: 50.0, 20: 100.0, 50: 242.5, 100: 475.0, 500: 2325.0, 1000: 4500.0}
DESC = {5: 0, 10: 0, 20: 0, 50: 3, 100: 5, 500: 7, 1000: 10}


def run(coro):
    async def _w():
        cli = AsyncIOMotorClient(os.environ["MONGO_URL"])
        try:
            return await coro(cli[os.environ["DB_NAME"]])
        finally:
            cli.close()
    return asyncio.new_event_loop().run_until_complete(_w())


def mk(kind):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i385{kind}{uuid.uuid4().hex[:6]}"
    DB.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i385 {kind}", "role": "patient", "created_at": now,
                         "perfil_inicial": kind, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    r = requests.post(f"{API}/offices", headers={"Authorization": f"Bearer {tok}"}, json={"name": f"TEST_i385 {kind}", "kind": kind}, timeout=30)
    assert r.status_code in (200, 201), r.text
    oid = r.json()["office_id"]
    return {"uid": uid, "oid": oid, "h": {"Authorization": f"Bearer {tok}", "X-Office-Id": oid}}


def sub_ativa(oid, plano="ilim_contador", **kw):
    DB.subscriptions.update_one({"office_id": oid}, {"$set": {"office_id": oid, "ilimitado": True, "status": "ativa", "plano": plano, "periodicidade": "mensal",
                                                             "pago_ate": datetime.now(timezone.utc) + timedelta(days=20), "bloqueado": False, **kw}}, upsert=True)


@pytest.fixture(scope="module")
def offs():
    c, e, s = mk("contabil"), mk("empresa"), mk("contabil")  # c: ativa; e: sem assinatura; s: consumo/limite
    sub_ativa(c["oid"])
    sub_ativa(s["oid"])
    yield {"c": c, "e": e, "s": s}
    for o in (c, e, s):
        for col in ("subscriptions", "billing_orders", "credit_grants", "credit_usos_extra", "consumos", "invoice_lines", "office_members", "office_ai_history",
                    "office_prefs", "acesso_espaco_log"):
            DB[col].delete_many({"office_id": o["oid"]})
        DB.offices.delete_one({"office_id": o["oid"], "name": {"$regex": "^TEST_i385"}})
        DB.users.delete_one({"user_id": o["uid"]})


# --- tabela de pacotes (unidade)
class TestPacotesUnit:
    def test_valores(self):
        p = {x["creditos"]: x for x in _cob.pacotes_uso("ilim_contador")}
        assert {k: v["valor"] for k, v in p.items()} == ESPERADO
        assert {k: v["desconto_pct"] for k, v in p.items()} == DESC

    def test_mesmo_valor_todos_planos(self):
        for pl in ("ilim_contador_inter", "ilim_empresa_pro", "ilim_escritorio"):
            if pl in _cob.LIMITE_MES:
                assert {x["creditos"]: x["valor"] for x in _cob.pacotes_uso(pl)} == ESPERADO, pl


# --- GET uso / billing / assinaturas
class TestCatalogo:
    def test_uso_pacotes(self, offs):
        d = requests.get(f"{API}/office/uso", headers=offs["c"]["h"]).json()
        assert {x["creditos"]: x["valor"] for x in d["pacotes"]} == ESPERADO
        assert d["ia"]["ativa"] is True and d["ia"]["creditos_por_pergunta"] == 1 and d["folha"]["ativa"] is True

    def test_uso_sem_plano_sem_pacotes(self, offs):
        d = requests.get(f"{API}/office/uso", headers=offs["e"]["h"]).json()
        assert d["pacotes"] == [] and d["plano"] is None

    def test_billing_catalogo_sem_volume(self, offs):
        r = requests.get(f"{API}/office/billing", headers=offs["c"]["h"])
        assert r.status_code == 200, r.text
        cat = r.json()["catalogo"]
        planos = [p["plano"] for p in cat["ilimitados"]]
        assert planos and not any(p.endswith("_volume") or "consumidor" in p for p in planos), planos
        assert {x["creditos"]: x["valor"] for x in cat["pacotes_avulsos"]} == ESPERADO
        assert cat["credito_unit"] == 5.0 and cat["folha"] is None and cat["peca"] is None

    def test_assinaturas_sem_volume(self, offs):
        r = requests.get(f"{API}/office/assinaturas", headers=offs["c"]["h"])
        assert r.status_code == 200, r.text
        txt = str(r.json())
        assert "_volume" not in txt and "ilim_consumidor" not in txt, txt[:500]

    def test_adicionais_so_wl_assento(self, offs):
        r = requests.get(f"{API}/office/adicionais", headers=offs["c"]["h"])
        assert r.status_code == 200
        assert sorted(i["chave"] for i in r.json()["itens"]) == ["assento", "marca_propria"]


# --- POST pedidos
class TestPedidos:
    def test_pacote_50(self, offs):
        r = requests.post(f"{API}/office/billing/orders", headers=offs["c"]["h"], json={"pacote_usos": 50, "periodicidade": "mensal", "forma": "UNDEFINED"})
        assert r.status_code == 200, r.text
        o = r.json()
        assert o["total"] == 242.5 and o["status"] == "aguardando_pagamento"
        assert [i["tipo"] for i in o["itens"]] == ["pacote_usos"] and o["itens"][0]["usos"] == 50
        assert DB.billing_orders.find_one({"order_id": o["order_id"]})["total"] == 242.5
        offs["c"]["order"] = o["order_id"]

    def test_pacote_invalido(self, offs):
        r = requests.post(f"{API}/office/billing/orders", headers=offs["c"]["h"], json={"pacote_usos": 7})
        assert r.status_code == 400 and r.json()["detail"] == "pacote_usos_invalido"

    def test_pacote_sem_assinatura(self, offs):
        r = requests.post(f"{API}/office/billing/orders", headers=offs["e"]["h"], json={"pacote_usos": 10})
        assert r.status_code == 400, r.text

    @pytest.mark.parametrize("flag", ["folha", "peca", "ia"])
    def test_ad01(self, offs, flag):
        r = requests.post(f"{API}/office/billing/orders", headers=offs["c"]["h"], json={flag: True})
        assert r.status_code == 400 and r.json()["detail"]["codigo"] == "AD-01", r.text

    def test_volume_fora(self, offs):
        r = requests.post(f"{API}/office/billing/orders", headers=offs["c"]["h"], json={"plano": "ilim_contador_volume", "periodicidade": "mensal"})
        assert r.status_code == 400 and r.json()["detail"] == "plano_fora_de_venda", r.text

    def test_confirmar_vira_grant_365(self, offs):
        oid_ = offs["c"].get("order")
        if not oid_:
            pytest.skip("sem pedido")
        run(lambda db: _cob.pagar_pedido(db, oid_))
        g = DB.credit_grants.find_one({"office_id": offs["c"]["oid"], "tipo": "pacote"})
        assert g and g["quantidade"] == 50
        exp = g["expira_em"].replace(tzinfo=timezone.utc) - datetime.now(timezone.utc)
        assert 364 <= exp.days <= 365, exp
        s = DB.subscriptions.find_one({"office_id": offs["c"]["oid"]})
        assert s["plano"] == "ilim_contador" and s["status"] == "ativa"
        d = requests.get(f"{API}/office/uso", headers=offs["c"]["h"]).json()
        assert d["pacote"] == 50, d


# --- consumo acima do limite (ia-conversa = rota /office/ai/ask)
class TestConsumoExtra:
    def _lotar(self, oid):
        lim = _cob.LIMITE_MES["ilim_contador"]
        DB.consumos.insert_one({"office_id": oid, "key": f"TEST_lot{uuid.uuid4().hex}", "servico": "TEST_lote", "creditos": 0, "status": "ilimitado",
                                "custo_normal": lim, "at": datetime.now(timezone.utc)})

    def test_ordem_extras_depois_pacote_depois_limite(self, offs):
        oid = offs["s"]["oid"]
        self._lotar(oid)
        DB.subscriptions.update_one({"office_id": oid}, {"$set": {"usos_extras": 1}})
        t = datetime.now(timezone.utc)
        gid = f"TEST_g{uuid.uuid4().hex[:8]}"
        DB.credit_grants.insert_one({"grant_id": gid, "office_id": oid, "tipo": "pacote", "quantidade": 1, "valor_pago": 5.0, "ativo": True, "prioridade": 2,
                                     "at": t, "paid_at": t, "expira_em": t + timedelta(days=365)})
        r1 = run(lambda db: _cob.consumir(db, oid, f"ask:{uuid.uuid4().hex}", "ia-conversa", perfil="contabil"))
        assert r1["status"] == "ilimitado_extra"
        assert DB.subscriptions.find_one({"office_id": oid})["usos_extras"] == 0
        r2 = run(lambda db: _cob.consumir(db, oid, f"ask:{uuid.uuid4().hex}", "ia-conversa", perfil="contabil"))
        assert r2["status"] == "ilimitado_pacote"
        assert DB.credit_grants.find_one({"grant_id": gid})["quantidade"] == 0
        assert DB.credit_usos_extra.count_documents({"office_id": oid, "grant_id": gid, "motivo": "ia-conversa"}) == 1
        with pytest.raises(_cob.LimiteUso):
            run(lambda db: _cob.consumir(db, oid, f"ask:{uuid.uuid4().hex}", "ia-conversa", perfil="contabil"))

    def test_ai_ask_sem_credito_402(self, offs):
        r = requests.post(f"{API}/office/ai/ask", headers=offs["s"]["h"], json={"pergunta": "TEST_ quanto custa?"}, timeout=60)
        assert r.status_code == 402 and r.json()["detail"]["codigo"] == "IA-02", r.text

    def test_uso_mostra_conversa(self, offs):
        d = requests.get(f"{API}/office/uso", headers=offs["s"]["h"]).json()
        nomes = [x["servico"] for x in d["por_servico"]]
        assert "Conversa com a IA" in nomes, nomes
        assert d["pacote_usados"] == 1 and d["restam"] == 0


# --- gates folha / peças
class TestGates:
    def test_folha_ativa_sem_adicional(self, offs):
        r = requests.get(f"{API}/folha/painel", headers=offs["c"]["h"])
        assert r.status_code == 200, r.text

    def test_folha_sem_assinatura(self, offs):
        r = requests.get(f"{API}/folha/painel", headers=offs["e"]["h"])
        assert r.status_code == 402 and r.json()["detail"] == "folha_exige_assinatura", r.text

    def test_peca_ativa_passa_gate(self, offs):
        r = requests.post(f"{API}/office/cases/TEST_naoexiste/pecas/questionario", headers=offs["c"]["h"], json={"slug": "recurso-negativa"})
        assert r.status_code != 402, r.text

    def test_peca_sem_assinatura(self, offs):
        r = requests.post(f"{API}/office/cases/TEST_naoexiste/pecas/questionario", headers=offs["e"]["h"], json={"slug": "recurso-negativa"})
        assert r.status_code == 402 and r.json()["detail"] == "peca_exige_assinatura", r.text
