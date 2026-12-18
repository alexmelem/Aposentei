# Iter388: unit tests for the WhatsApp bot state machine (core/wabot.passo), the _wa_bot glue (monkeypatched sender, no real send)
# and the disparo {valor}/{data} filter (sem_conta) in-process. Requires /tmp/iter387.json (ui_setup_iter387_modelos.py setup).
import asyncio
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, "/app/backend")
from core import wabot as B  # noqa: E402

LOOP = asyncio.new_event_loop()
CFG = {**B.padrao("escritorio"), "ativo": True}


# ---- passo(): pure state machine
class TestPasso:
    def test_start_greeting_menu(self):
        r = B.passo(CFG, None, "oi", 0)
        assert r["no"] == "raiz" and CFG["saudacao"] in r["texto"] and "1 - Benefício do INSS" in r["texto"] and "0 - Voltar" not in r["texto"]

    def test_submenu_and_back(self):
        r = B.passo(CFG, "raiz", "1", 0)
        assert r["no"] == "0" and "0 - Voltar ao início" in r["texto"] and "1 - Aposentadoria" in r["texto"]
        r2 = B.passo(CFG, "0", "0", 0)
        assert r2["no"] == "raiz" and r2["atendente"] is None and "5 - Falar com a equipe" in r2["texto"]

    def test_responder_and_variants(self):
        r = B.passo(CFG, "raiz", "opção 3", 0)
        assert r["atendente"] is None and "Digite 0" in r["texto"] and r["caminho"] == ["Enviar documentos"]
        assert B.escolher(CFG["opcoes"], "4.") == 3 and B.escolher(CFG["opcoes"], "falar com a equipe") == 4 and B.escolher(CFG["opcoes"], "99") is None

    def test_submenu_atendente(self):
        r = B.passo(CFG, "0", "2", 0)
        assert r["atendente"]["titulo"] == "Auxílio-doença ou incapacidade" and r["caminho"] == ["Benefício do INSS (aposentadoria, auxílio, BPC)", "Auxílio-doença ou incapacidade"]

    def test_three_invalid_escalate(self):
        r1 = B.passo(CFG, "raiz", "blá", 0)
        assert r1["invalidas"] == 1 and r1["atendente"] is None and CFG["msg_invalida"] in r1["texto"]
        r2 = B.passo(CFG, "raiz", "blá", r1["invalidas"])
        assert r2["invalidas"] == 2 and r2["atendente"] is None
        r3 = B.passo(CFG, "raiz", "blá", r2["invalidas"])
        assert r3["atendente"] is not None and r3["texto"] == CFG["msg_atendente"]

    def test_stale_submenu_index(self):
        r = B.passo(CFG, "7", "1", 0)  # submenu index no longer exists -> treated as root
        assert r["caminho"] and r["no"] == "0"  # option 1 of root opens its submenu


# ---- _wa_bot glue + disparo filter in-process (fake sender; office has no WhatsApp in DB)
@pytest.fixture(scope="module")
def S():
    import server as S
    return S


def test_wa_bot_glue(S):
    async def main():
        oid = f"of_TEST_bot_{uuid.uuid4().hex[:6]}"
        await S.db.offices.insert_one({"office_id": oid, "name": "TEST Bot Adv", "kind": "escritorio", "created_at": S.now_utc(), "wa": {"x": 1},
                                       "wa_bot": {**S._bot.padrao("escritorio"), "ativo": True}})
        env = []
        orig = (S._wa_creds, S._wa_envio_bruto)
        S._wa_creds = lambda o: True

        async def fake(o, f, t):
            env.append(t); return uuid.uuid4().hex
        S._wa_envio_bruto = fake
        fone = "5511900003880"
        await S.db.office_wa_conversas.insert_one({"office_id": oid, "phone": fone, "nome": "TEST Maria Souza", "client_id": None})
        try:
            async def msg(t):
                c = await S.db.office_wa_conversas.find_one({"office_id": oid, "phone": fone}, {"_id": 0})
                return await S._wa_bot(oid, fone, t, c)
            assert await msg("oi") and "TEST" in env[-1] and "TEST Bot Adv" in env[-1]
            assert await msg("x") and await msg("y") and await msg("z")  # 3 invalid -> escalate
            c = await S.db.office_wa_conversas.find_one({"office_id": oid, "phone": fone}, {"_id": 0})
            assert c["fila"] is True and c["client_id"]
            cl = await S.db.office_clients.find_one({"office_id": oid}, {"_id": 0})
            assert cl["origem"] == "robo_whatsapp"
            assert await S.db.office_crm_tarefas.count_documents({"office_id": oid}) == 1
            n = len(env)
            assert await msg("olá") is False and len(env) == n
        finally:
            S._wa_creds, S._wa_envio_bruto = orig
            for col in ["offices", "office_wa_conversas", "office_wa_msgs", "office_clients", "office_crm_contatos", "office_crm_tarefas"]:
                await S.db[col].delete_many({"office_id": oid})
    LOOP.run_until_complete(main())


def test_disparo_sem_conta(S):
    st = json.load(open("/tmp/iter387.json"))
    oid = st["office_id"]

    async def main():
        o = await S.db.offices.find_one({"office_id": oid}, {"_id": 0})
        ctx = {"office_id": oid, "role": "proprietario", "user_id": st["user_id"], "office": o}
        c1 = (await S.db.office_clients.find_one({"office_id": oid, "whatsapp": st["phone"]}, {"_id": 0}))["client_id"]
        c2 = f"oc_TEST_{uuid.uuid4().hex[:8]}"
        await S.db.office_clients.insert_one({"office_id": oid, "client_id": c2, "name": "TEST_Sem Conta", "whatsapp": "5511900003881", "etapa": "triagem",
                                              "created_at": S.now_utc(), "created_by": st["user_id"], "responsavel": None})
        lid = f"lc_TEST_{uuid.uuid4().hex[:8]}"
        hoje = datetime.now(timezone.utc).date()
        await S.db.gestao_lanc.insert_one({"lanc_id": lid, "office_id": oid, "client_id": c1, "tipo": "receber", "valor": 321.0,
                                           "vencimento": (hoje + timedelta(days=5)).isoformat(), "pago_em": None, "removido_em": None})
        orig = S._wa_creds
        S._wa_creds = lambda o: True
        did = None
        try:
            body = S.DisparoIn(texto="Olá {nome}, a parcela de {valor} vence em {data}.", etapas=["triagem"])
            r = await S.disp_criar(body, ctx)
            did = r["disparo_id"]
            await S.db.office_crm_disparos.update_one({"disparo_id": did}, {"$set": {"status": "cancelado"}})
            d = await S.db.office_crm_disparos.find_one({"disparo_id": did}, {"_id": 0})
            assert r["total"] == 1 and r["sem_conta"] == 1, r
            assert d["destinos"][0]["client_id"] == c1 and d["destinos"][0]["valor"] == "R$ 321,00"
            await S.db.gestao_lanc.delete_one({"lanc_id": lid})
            with pytest.raises(S.HTTPException) as e:
                await S.disp_criar(body, ctx)
            assert e.value.status_code == 422 and e.value.detail == "sem_conta_aberta"
        finally:
            S._wa_creds = orig
            if did:
                await S.db.office_crm_disparos.delete_one({"disparo_id": did})
            await S.db.gestao_lanc.delete_one({"lanc_id": lid})
            await S.db.office_clients.delete_one({"client_id": c2})
    LOOP.run_until_complete(main())
