"""Simulação dos acertos da Conta Digital com o Asaas falso (nada sai para a API real)."""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
import server as S  # noqa: E402

OID = "TESTSIM_baas"
WM = "wallet-mestre-sim"
CHAMADAS = []


async def fake(method, path, key, body=None, params=None, base=None):
    CHAMADAS.append((method, path, body))
    if path == "/payments" and (params or {}).get("status") == "RECEIVED":
        return {"data": [
            {"id": "pay_A", "status": "RECEIVED", "value": 100, "netValue": 98, "paymentDate": "2026-12-10", "split": [{"walletId": WM, "totalValue": 1.96, "status": "DONE"}]},
            {"id": "pay_B", "status": "RECEIVED", "value": 200, "netValue": 196, "paymentDate": "2026-12-11", "split": []},
            {"id": "pay_X", "status": "RECEIVED", "value": 50, "netValue": 49, "paymentDate": "2026-12-12"}], "hasMore": False}
    if path == "/payments/pay_X":
        return {"id": "pay_X", "split": []}
    if path == "/payments/pay_C":
        return {"id": "pay_C", "status": "PENDING"}
    if path == "/payments":
        return {"data": [], "hasMore": False}
    if path == "/financialTransactions":
        return {"data": [{"date": "2026-12-10", "description": "Cobrança recebida", "value": 98, "type": "PAYMENT_RECEIVED", "balance": 98},
                         {"date": "2026-12-10", "description": "Taxa", "value": -1.99, "type": "PAYMENT_FEE", "balance": 96.01}], "hasMore": False}
    if path == "/finance/balance":
        return {"balance": 300.0}
    if path == "/transfers":
        return {"id": "tr_auto1", "status": "PENDING"}
    raise AssertionError(path)


async def main():
    db = S.db
    S._baas = fake
    S._baas_wallet_mestre = lambda: asyncio.sleep(0, WM)
    S._baas_key = lambda c: "k"
    S._baas_avisar_equipe = lambda *a: asyncio.sleep(0)
    S._baas_avisar_donos = lambda *a: asyncio.sleep(0)
    for col in ("baas_contas", "baas_transacoes", "baas_conciliacoes", "baas_fechamentos", "gestao_lanc", "baas_previas", "baas_saques"):
        await db[col].delete_many({"office_id": OID})
    await db.baas_contas.insert_one({"office_id": OID, "enc": b"x", "status": "APPROVED", "nome": "Sim"})
    base = {"office_id": OID, "tipo": "COBRANCA", "forma": "PIX", "taxa_pct": 2.0, "em": S.now_utc(), "contraparte": "Cliente"}
    await db.baas_transacoes.insert_many([
        {**base, "asaas_id": "pay_A", "valor": 100, "status": "PENDING", "lanc_id": "lc1"},
        {**base, "asaas_id": "pay_B", "valor": 200, "status": "RECEIVED", "pago_em": S.now_utc(), "valor_liquido": 196},
        {**base, "asaas_id": "pay_C", "valor": 70, "status": "RECEIVED", "pago_em": S.now_utc()}])
    await db.gestao_lanc.insert_one({"office_id": OID, "lanc_id": "lc1", "tipo": "receber", "valor": 100, "pago_em": None, "removido_em": None, "cobranca": {"asaas_id": "pay_A"}})
    c = await db.baas_contas.find_one({"office_id": OID})
    r = await S._baas_conciliar_conta(c)
    print("corrigidos", [x["tipo"] for x in r["corrigidos"]])
    print("divergencias", [x["tipo"] for x in r["divergencias"]])
    assert {x["tipo"] for x in r["corrigidos"]} == {"pagamento_sem_aviso", "baixa_financeiro"}
    assert {x["tipo"] for x in r["divergencias"]} == {"taxa_ausente", "fora_do_app", "pago_so_no_app"}
    lc = await db.gestao_lanc.find_one({"office_id": OID, "lanc_id": "lc1"})
    assert lc["pago_em"] == "2026-12-10" and lc["baixa"] == "conta_digital"
    a = await db.baas_transacoes.find_one({"asaas_id": "pay_A"})
    assert a["taxa_status"] == "ok" and a["taxa_real"] == 1.96
    # segunda rodada: nada novo para corrigir
    r2 = await S._baas_conciliar_conta(await db.baas_contas.find_one({"office_id": OID}))
    print("2a rodada corrigidos", r2["corrigidos"])
    assert not r2["corrigidos"]
    f = await S._baas_fechar(c, "2026-12")
    print("fechamento", {k: f[k] for k in ("cobrancas_pagas", "recebido_bruto", "recebido_liquido", "taxa_plataforma", "tarifas_asaas", "saldo_final")})
    pdf = S._baas_fech_pdf({"name": "Sim"}, f)
    assert pdf[:4] == b"%PDF"
    print("pdf bytes", len(pdf))
    # saque automático: 300 de saldo, mantém 100, mínimo 50 -> saca 200 uma vez por dia
    await db.baas_contas.update_one({"office_id": OID}, {"$set": {"saque": {"ativo": True, "frequencia": "diaria", "dia": 1, "manter": 100, "minimo": 50, "pixTipo": "CPF", "pixChave": "52998224725"}}})
    c = await db.baas_contas.find_one({"office_id": OID})
    t1 = await S._baas_saque_auto(c, "2026-12-19")
    t2 = await S._baas_saque_auto(c, "2026-12-19")
    tr = [x for x in CHAMADAS if x[1] == "/transfers"]
    print("saque", t1, t2, tr[0][2]["value"])
    assert t1 and t2 is None and len(tr) == 1 and tr[0][2]["value"] == 200
    # sem saldo e falha também entram no painel de saques
    await db.baas_contas.update_one({"office_id": OID}, {"$set": {"saque.minimo": 5000}})
    await S._baas_saque_auto(await db.baas_contas.find_one({"office_id": OID}), "2026-12-20")
    await db.baas_contas.update_one({"office_id": OID}, {"$set": {"saque.minimo": 50}})

    async def recusa(method, path, key, body=None, params=None, base=None):
        if path == "/transfers":
            raise S.HTTPException(status_code=422, detail={"codigo": "CD-01", "texto": "Chave Pix inválida"})
        return await fake(method, path, key, body, params)
    S._baas = recusa
    await S._baas_saque_auto(await db.baas_contas.find_one({"office_id": OID}), "2026-12-21")
    S._baas = fake
    p = await S.admin_baas_saques(mes="2026-12", admin={})
    meus = [x for x in p["itens"] if x["office_id"] == OID]
    print("painel", sorted(x["status"] for x in meus), [x["motivo"] for x in meus if x["status"] == "falhou"])
    assert sorted(x["status"] for x in meus) == ["enviado", "falhou", "sem_saldo"]
    po = [x for x in p["por_escritorio"] if x["enviados"] == 1 and x["falhas"] == 1 and x["sem_saldo"] == 1]
    assert po and po[0]["valor"] == 200
    await db.baas_saques.delete_many({"office_id": OID})
    # bloqueio impede cobrar
    await db.baas_contas.update_one({"office_id": OID}, {"$set": {"bloqueada": True}})
    try:
        await S._baas_aprovada({"office_id": OID})
        raise SystemExit("bloqueio falhou")
    except S.HTTPException as e:
        print("bloqueada ->", e.status_code)
        assert e.status_code == 423
    for col in ("baas_contas", "baas_transacoes", "baas_conciliacoes", "baas_fechamentos", "gestao_lanc", "baas_previas", "baas_saques"):
        await db[col].delete_many({"office_id": OID})
    print("OK")

asyncio.run(main())
