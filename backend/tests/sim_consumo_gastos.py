"""Simulação: contas de consumo recorrentes (lembrete e estado) e gastos por categoria (dados só TESTSIM)."""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
import server as S  # noqa: E402

OID = "TESTSIM_gc"
COLS = ("forn_pagamentos", "folha_pagamentos", "gestao_lanc", "cobranca_avisos", "gasto_metas")
LUZ = "8" + "3" * 47


async def main():
    db = S.db
    for c in COLS:
        await db[c].delete_many({"office_id": OID})
    hoje = S.datetime.now(S.TZ).date()
    venc_ant = (hoje - S.timedelta(days=27)).isoformat()  # paga no mês passado: a próxima vence em ~3 dias
    await db.forn_pagamentos.insert_many([
        {"office_id": OID, "pag_id": "fp_TSgc1", "forn_id": "fo_luz", "fornecedor": "Equatorial", "descricao": "Conta de consumo", "valor": 150.0, "vencimento": venc_ant,
         "status": "pago", "pago_em": venc_ant, "linha": LUZ, "consumo": True, "lanc_id": "lc_TSgc1"},
        {"office_id": OID, "pag_id": "fp_TSgc2", "forn_id": "fo_pap", "fornecedor": "Papelaria", "descricao": "Papel", "valor": 80.0, "vencimento": venc_ant, "status": "pago", "pago_em": venc_ant, "linha": "", "lanc_id": "lc_TSgc2"}])
    await db.folha_pagamentos.insert_one({"office_id": OID, "empresa_id": "e", "competencia": "x", "func_id": "f", "valor": 2000.0, "status": "enviado", "em": S.now_utc()})
    await db.gestao_lanc.insert_many([
        {"office_id": OID, "lanc_id": "lc_TSgc1", "tipo": "pagar", "descricao": "Equatorial", "valor": 150.0, "categoria": "contas_consumo", "pago_em": venc_ant, "origem": "fornecedor", "removido_em": None, "vencimento": venc_ant},
        {"office_id": OID, "lanc_id": "lc_TSgc3", "tipo": "pagar", "descricao": "DAS do Simples", "valor": 300.0, "categoria": "impostos", "pago_em": hoje.isoformat(), "removido_em": None, "vencimento": hoje.isoformat()},
        {"office_id": OID, "lanc_id": "lc_TSgc4", "tipo": "pagar", "descricao": "Aluguel", "valor": 1000.0, "categoria": "aluguel", "pago_em": hoje.isoformat(), "removido_em": None, "vencimento": hoje.isoformat()}])
    cs = await S._contas_consumo(OID)
    assert len(cs) == 1 and cs[0]["forn_id"] == "fo_luz" and cs[0]["estado"] == "aguardando_foto", cs
    N = []
    async def notify(u, t, x, *a, **k): N.append(t)
    async def donos(oid): return ["u"]
    S._notify, S._baas_donos = notify, donos
    await S._consumo_lembretes(OID)
    await S._consumo_lembretes(OID)
    assert N.count("Conta de Equatorial chegando") == 1, N
    # nova lançada -> estado lancada
    await db.forn_pagamentos.insert_one({"office_id": OID, "pag_id": "fp_TSgc5", "forn_id": "fo_luz", "fornecedor": "Equatorial", "descricao": "Conta de consumo", "valor": 160.0,
                                         "vencimento": S._mais_um_mes(venc_ant), "status": "pendente", "linha": LUZ, "consumo": True})
    assert (await S._contas_consumo(OID))[0]["estado"] == "lancada"
    print("consumo ok")
    ctx = {"office_id": OID, "role": "proprietario", "office": {"office_id": OID}, "areas": None}
    tot = {}
    for a in {hoje.year, int(venc_ant[:4])}:
        g = await S.gastos(a, ctx)
        for k, v in g["totais"].items():
            tot[k] = tot.get(k, 0) + v
    assert tot == {"fornecedores": 80.0, "contas_consumo": 150.0, "salarios": 2000.0, "impostos": 300.0, "outras": 1000.0}, tot
    print("gastos ok")
    await db.gestao_lanc.insert_one({"office_id": OID, "lanc_id": "lc_TSgc6", "tipo": "receber", "descricao": "Honorários", "valor": 5000.0, "categoria": "honorarios", "pago_em": hoje.isoformat(), "removido_em": None, "vencimento": hoje.isoformat()})
    g = await S.gastos(hoje.year, ctx)
    m = g["meses"][hoje.month - 1]
    assert m["receitas"] == 5000.0 and m["resultado"] == round(5000.0 - m["gastos"], 2), m
    assert g["resultado"] == round(g["receitas"] - g["total"], 2)
    print("resultado ok")
    N.clear()
    await S.gastos_metas_salvar(S.GastoMetasIn(outras=500, impostos=1000), ctx)  # já estourada: avisa na hora
    try:
        await S.gastos_metas_salvar(S.GastoMetasIn(outras=1), {**ctx, "role": "advogado"})
        raise SystemExit("advogado salvou meta")
    except S.HTTPException as e:
        assert e.status_code == 403
    await S._gasto_metas_avisos(OID)
    await S._gasto_metas_avisos(OID)
    assert N == ["Outras despesas passou da meta do mês"], N
    assert (await S.gastos(hoje.year, ctx))["metas"]["outras"] == 500
    print("metas ok")
    r = await S.conferencia_nf_pdf(hoje.strftime("%Y-%m"), ctx)
    assert r.body[:4] == b"%PDF"
    print("pdf ok")
    for c in COLS:
        await db[c].delete_many({"office_id": OID})
    print("OK")

asyncio.run(main())
