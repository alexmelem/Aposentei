"""Simulação: conferência do extrato com nota, painel de vendas e trava do Portal do Funcionário (dados só TESTSIM)."""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
import server as S  # noqa: E402

OID = "TESTSIM_cf"
COLS = ("nfse_notas", "acbr_docs", "baas_transacoes", "forn_pagamentos", "folha_pagamentos", "folha_competencias", "gestao_lanc", "folha_funcionarios", "portal_pedidos")


async def main():
    db = S.db
    for c in COLS:
        await db[c].delete_many({"office_id": OID})
    dt = lambda d: S.datetime.fromisoformat(d + "T15:00:00+00:00")  # noqa: E731
    await db.nfse_notas.insert_many([
        {"office_id": OID, "nf_id": "nf_TS1", "referencia": "ts1", "status": "autorizada", "competencia": "2026-11-05", "valor": 1000.0, "client_id": "c1", "tomador_nome": "Maria Silva", "descricao": "Consultoria previdenciária", "numero": "11"},
        {"office_id": OID, "nf_id": "nf_TS2", "referencia": "ts2", "status": "autorizada", "competencia": "2026-11-20", "valor": 300.0, "client_id": "c9", "tomador_nome": "Pedro", "descricao": "Planejamento", "numero": "12"}])
    await db.acbr_docs.insert_one({"office_id": OID, "id": "TS3", "tipo": "nfe", "em": dt("2026-11-10"), "form": {"produtos": [{"descricao": "Caneta", "quantidade": 10, "valor_unitario": 2.5}]}})
    await db.baas_transacoes.insert_many([
        {"office_id": OID, "tipo": "COBRANCA", "asaas_id": "pay_TS1", "status": "RECEIVED", "valor": 1000.0, "client_id": "c1", "contraparte": "Maria Silva", "descricao": "Consultoria", "pago_em": dt("2026-11-08"), "em": dt("2026-11-01")},
        {"office_id": OID, "tipo": "COBRANCA", "asaas_id": "pay_TS2", "status": "RECEIVED", "valor": 450.0, "client_id": "c2", "contraparte": "João", "descricao": "Honorários", "pago_em": dt("2026-11-12"), "em": dt("2026-11-02")}])
    await db.forn_pagamentos.insert_many([
        {"office_id": OID, "pag_id": "fp_TS1", "status": "pago", "pago_em": "2026-11-15", "valor": 80.0, "fornecedor": "Papelaria", "descricao": "Papel", "nota": {"numero": "555"}},
        {"office_id": OID, "pag_id": "fp_TS2", "status": "pago", "pago_em": "2026-11-16", "valor": 99.0, "fornecedor": "Internet", "descricao": "Mensal"}])
    await db.folha_pagamentos.insert_one({"office_id": OID, "empresa_id": "e", "competencia": "2026-10", "func_id": "f1", "nome": "Ana", "valor": 2100.0, "status": "enviado", "em": dt("2026-11-05")})
    await db.gestao_lanc.insert_one({"office_id": OID, "lanc_id": "lc_TS", "tipo": "pagar", "descricao": "DAS do Simples", "valor": 120.0, "categoria": "impostos", "pago_em": "2026-11-20", "removido_em": None, "vencimento": "2026-11-20"})
    ctx = {"office_id": OID, "role": "proprietario", "user_id": "u", "office": {"office_id": OID, "name": "TESTSIM"}, "areas": None}
    c = await S._conferencia(ctx, "2026-11")
    assert [x["asaas_id"] for x in c["entradas"]["com_nota"]] == ["pay_TS1"] and [x["asaas_id"] for x in c["entradas"]["sem_nota"]] == ["pay_TS2"]
    assert {n["nf_id"] for n in c["notas_sem_entrada"]} == {"nf_TS2", "acbr:TS3"}
    assert len(c["fornecedores"]["com_nota"]) == 1 and c["fornecedores"]["sem_nota"][0]["pag_id"] == "fp_TS2"
    assert c["salarios"][0]["valor"] == 2100.0 and c["guias"][0]["valor"] == 120.0 and c["pendencias"] == 4
    await S.conferencia_vincular(S.ConfVinculoIn(asaas_id="pay_TS2", nf_id="nf_TS2"), ctx)
    c = await S._conferencia(ctx, "2026-11")
    assert c["pendencias"] == 2 and not c["entradas"]["sem_nota"]
    pdf = await S.conferencia_nf_pdf("2026-11", ctx)
    assert pdf.body[:4] == b"%PDF"
    pv = await S.painel_vendas(2026, ctx)
    assert pv["meses"][10]["servico_qtd"] == 2 and pv["meses"][10]["produto_valor"] == 25.0 and pv["produtos_top"][0]["nome"] == "Caneta"
    assert pv["funil"]["recebido"] == 2 and pv["funil"]["nota"] == 2
    print("conferencia ok, painel ok")
    # portal: CPF certo mas dados não conferem -> pedido para a empresa; nome confere -> libera
    await db.folha_funcionarios.insert_one({"office_id": OID, "empresa_id": "e", "func_id": "fTS", "nome": "Ana Paula Souza", "cpf": "52998224725", "email": "ana@x.com"})
    S._baas_donos = lambda oid: asyncio.sleep(0, result=[])
    fs = await S._portal_funcs({"user_id": "u_intruso", "cpf": "52998224725", "name": "Carlos Lima"}, pend := [])
    assert not fs and len(pend) == 1 and await db.portal_pedidos.count_documents({"office_id": OID, "status": "pendente"}) == 1
    fs = await S._portal_funcs({"user_id": "u_ana", "cpf": "52998224725", "name": "ana souza"}, [])
    assert fs and (await db.folha_funcionarios.find_one({"func_id": "fTS"}))["portal_user_id"] == "u_ana"
    assert not await S._portal_funcs({"user_id": "u_intruso", "cpf": "52998224725", "name": "Ana Souza"}, [])  # já é de outra conta
    print("portal ok")
    for c_ in COLS:
        await db[c_].delete_many({"office_id": OID})
    print("OK")

asyncio.run(main())
