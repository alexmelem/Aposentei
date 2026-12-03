"""Etapa 7: cobrança, consumo e estorno (RQ-045 a RQ-052, RQ-104 a RQ-107; T-MDB-03 a T-MDB-06)."""
import asyncio
import sys
import uuid
from datetime import timedelta

sys.path.insert(0, "/app/backend")
import cobranca as cob  # noqa: E402
import server  # noqa: E402
from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402

_LOOP = asyncio.new_event_loop()
_DB = {}


def run(coro_fn):
    asyncio.set_event_loop(_LOOP)
    if "db" not in _DB:
        _DB["db"] = AsyncIOMotorClient(server.os.environ["MONGO_URL"])[server.os.environ["DB_NAME"]]
        _LOOP.run_until_complete(cob.ensure_indexes(_DB["db"]))
    return _LOOP.run_until_complete(coro_fn(_DB["db"]))


def _oid():
    return f"of_TESTcob{uuid.uuid4().hex[:8]}"


async def _grant(db, oid, tipo="pacote", n=3, valor=36.0, bonus=0, paid_days_ago=0, origem=None):
    return await cob.conceder(db, oid, tipo, n, valor, origem or uuid.uuid4().hex, bonus=bonus, paid_at=cob.now() - timedelta(days=paid_days_ago),
                              expira_em=(cob.now() + timedelta(days=30)) if tipo == "plano" else None)


async def _qtd(db, gid):
    return (await db.credit_grants.find_one({"grant_id": gid}))["quantidade"]


def test_t_mdb_03_saldo_insuficiente_sem_debito():
    async def t(db):
        oid = _oid()
        g = await _grant(db, oid, n=3)
        try:
            await cob.consumir(db, oid, "k-" + uuid.uuid4().hex, "acao-justica")  # custa 4
            assert False
        except cob.SaldoInsuficiente:
            pass
        assert await _qtd(db, g["grant_id"]) == 3
        assert await db.consumos.count_documents({"office_id": oid, "status": "debitado"}) == 0
    run(t)


def test_t_mdb_04_dez_debitos_simultaneos_com_saldo_tres():
    async def t(db):
        oid = _oid()
        g = await _grant(db, oid, n=3)
        res = await asyncio.gather(*[cob.debitar(db, oid, 1) for _ in range(10)], return_exceptions=True)
        assert sum(1 for r in res if isinstance(r, str)) == 3
        assert sum(1 for r in res if isinstance(r, cob.SaldoInsuficiente)) == 7
        assert await _qtd(db, g["grant_id"]) == 0
    run(t)


def test_t_mdb_05_chave_repetida_sem_novo_debito():
    async def t(db):
        oid = _oid()
        g = await _grant(db, oid, n=10)
        a = await cob.consumir(db, oid, "k-rep-" + oid, "simulacao-aposentadoria")
        b = await cob.consumir(db, oid, "k-rep-" + oid, "simulacao-aposentadoria")
        assert a["status"] == b["status"] == "debitado" and b["repetido"] and a["grant_id"] == b["grant_id"]
        assert await _qtd(db, g["grant_id"]) == 8
        assert await db.consumos.count_documents({"office_id": oid}) == 1
    run(t)


def test_t_mdb_06_mesma_chave_simultanea_um_debito():
    async def t(db):
        oid = _oid()
        g = await _grant(db, oid, n=10)
        res = await asyncio.gather(*[cob.consumir(db, oid, "k-sim-" + oid, "simulacao-aposentadoria") for _ in range(5)])
        assert all(r["status"] == "debitado" for r in res)
        assert await _qtd(db, g["grant_id"]) == 8
        assert await db.consumos.count_documents({"office_id": oid}) == 1
    run(t)


def test_plano_antes_de_pacote():
    async def t(db):
        oid = _oid()
        pac = await _grant(db, oid, "pacote", n=5, valor=60)
        pla = await _grant(db, oid, "plano", n=5, valor=349)
        r = await cob.consumir(db, oid, "k-" + uuid.uuid4().hex, "simulacao-aposentadoria")
        assert r["grant_id"] == pla["grant_id"] and await _qtd(db, pac["grant_id"]) == 5
    run(t)


def test_credito_de_plano_sem_acumulo():
    async def t(db):
        oid = _oid()
        a = await _grant(db, oid, "plano", n=50, valor=349)
        b = await _grant(db, oid, "plano", n=50, valor=349)
        s = await cob.saldo(db, oid)
        assert s["por_tipo"]["plano"] == 50
        assert not (await db.credit_grants.find_one({"grant_id": a["grant_id"]}))["ativo"] and b["ativo"]
    run(t)


def test_boas_vindas_unica_mesmo_concorrente():
    async def t(db):
        oid = _oid()
        res = await asyncio.gather(*[cob.garantir_boas_vindas(db, oid) for _ in range(6)])
        assert sum(res) == 1 and (await cob.saldo(db, oid))["por_tipo"]["boas_vindas"] == 10
    run(t)


def test_rascunho_sem_consumo_e_reaproveitamento_com_desconto():
    async def t(db):
        oid = _oid()
        g = await _grant(db, oid, n=10)
        r = await cob.consumir(db, oid, "k-" + uuid.uuid4().hex, "analise-revisao", rascunho=True)
        assert r["status"] == "rascunho" and r["creditos"] == 0 and await _qtd(db, g["grant_id"]) == 10
        r2 = await cob.consumir(db, oid, "k-" + uuid.uuid4().hex, "analise-revisao", reaproveita=True)
        assert r2["creditos"] == 3 and await _qtd(db, g["grant_id"]) == 7
    run(t)


def test_fatura_com_linhas_separadas():
    async def t(db):
        oid = _oid()
        itens = cob.montar_itens("escritorio", "mensal", True, True, 1, 20)
        await db.billing_orders.insert_one({"order_id": "bo_TEST" + oid, "office_id": oid, "itens": itens, "total": sum(i["valor"] for i in itens),
                                            "status": "aguardando_pagamento", "created_at": cob.now()})
        await cob.pagar_pedido(db, "bo_TEST" + oid)
        await cob.pagar_pedido(db, "bo_TEST" + oid)  # repetição não duplica
        f = await cob.fatura(db, oid)
        tipos = [ln["tipo"] for ln in f["ciclos"][0]["linhas"]]
        assert tipos == ["plano", "taxa", "taxa", "taxa", "pacote"]
        assert f["ciclos"][0]["total"] == 349 + 149 + 129 + 29 + 238
        s = await cob.saldo(db, oid)
        assert s["por_tipo"]["plano"] == 50 and s["por_tipo"]["pacote"] == 20
        sub = await db.subscriptions.find_one({"office_id": oid})
        assert sub["ia"]["restante"] == 150 and sub["plano"] == "escritorio"
    run(t)


def test_franquia_esgotada_bloqueia_sem_cobrar_e_historico_legivel():
    async def t(db):
        oid = _oid()
        await db.subscriptions.insert_one({"office_id": oid, "status": "ativa", "ia": {"ativa": True, "franquia": 150, "restante": 1}})
        await db.office_ai_history.insert_one({"office_id": oid, "pergunta": "p1", "resposta": "r1", "at": cob.now()})
        await cob.ia_debitar(db, oid)
        try:
            await cob.ia_debitar(db, oid)
            assert False
        except cob.FranquiaEsgotada:
            pass
        assert (await db.subscriptions.find_one({"office_id": oid}))["ia"]["restante"] == 0
        assert await db.office_ai_history.count_documents({"office_id": oid}) == 1
        assert await db.invoice_lines.count_documents({"office_id": oid}) == 0
    run(t)


def test_estorno_integral_sem_consumo():
    async def t(db):
        oid = _oid()
        g = await _grant(db, oid, "plano", n=50, valor=349)
        r = await cob.estornar(db, oid, "desistencia", g["grant_id"])
        assert r["integral"] and r["valor"] == 349.0 and await _qtd(db, g["grant_id"]) == 0
        r2 = await cob.estornar(db, oid, "desistencia", g["grant_id"])
        assert r2["repetido"] and await db.invoice_lines.count_documents({"office_id": oid}) == 1
    run(t)


def test_estorno_proporcional_tres_casos():
    async def t(db):
        casos = [  # (valor, concedido, bônus, consumir, esperado)
            (349.0, 50, 0, 25, 174.50),   # metade
            (120.0, 10, 2, 7, 50.00),     # bônus no denominador: 120 x 5/12
            (100.0, 3, 0, 2, 33.34),      # 33,333... arredonda a favor do cliente
        ]
        for valor, n, bonus, uso, esperado in casos:
            oid = _oid()
            g = await _grant(db, oid, "pacote", n=n, valor=valor, bonus=bonus)
            await cob.debitar(db, oid, uso)
            r = await cob.estornar(db, oid, "desistencia", g["grant_id"])
            assert not r["integral"] and r["valor"] == esperado, (r, esperado)
    run(t)


def test_sem_estorno_integral_depois_de_sete_dias():
    async def t(db):
        oid = _oid()
        g = await _grant(db, oid, "pacote", n=10, valor=120, paid_days_ago=8)
        r = await cob.estornar(db, oid, "desistencia", g["grant_id"])
        assert not r["integral"] and r["valor"] == 120.0  # nada usado: proporcional dá o total
    run(t)


def test_sem_estorno_por_resultado_negativo_e_integral_em_falha():
    async def t(db):
        oid = _oid()
        g = await _grant(db, oid, n=10)
        c = await cob.consumir(db, oid, "k-falha-" + oid, "leitura-cnis-ppp")
        try:
            await cob.estornar(db, oid, "resultado_negativo", g["grant_id"])
            assert False
        except cob.SemEstorno as e:
            assert str(e) == "resultado_negativo_e_entrega"
        r = await cob.estornar(db, oid, "falha_leitura", consumo_key=c["key"])
        r2 = await cob.estornar(db, oid, "falha_leitura", consumo_key=c["key"])
        assert r["creditos"] == 2 and r2["repetido"] and await _qtd(db, g["grant_id"]) == 10
    run(t)


def test_concessao_congelada_nao_debita():
    async def t(db):
        oid = _oid()
        g = await _grant(db, oid, n=10)
        await db.credit_grants.update_one({"grant_id": g["grant_id"]}, {"$set": {"bloqueado": True}})
        try:
            await cob.debitar(db, oid, 1)
            assert False
        except cob.SaldoInsuficiente:
            pass
    run(t)


def test_escada_de_precos_valida():
    assert cob.validar_escada() == []
    orig = cob.CREDITO_AVULSO
    try:
        cob.CREDITO_AVULSO = 5.0
        assert "pacote_abaixo_do_plano_de_entrada" in cob.validar_escada()
    finally:
        cob.CREDITO_AVULSO = orig
