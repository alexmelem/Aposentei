"""Simulação das cobranças de clientes (avulsa, parcelada, mensal) nas duas contas, com o Asaas falso (nada sai para a API real)."""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
import server as S  # noqa: E402

OID, CID = "TESTSIM_cob", "oc_TESTSIM_cob"
WM = "wallet-mestre-sim"
CH = []
N = {"i": 0}


def novo(pre):
    N["i"] += 1
    return f"{pre}_{N['i']}"


async def fake(method, path, key, body=None, params=None, base=None):
    CH.append((method, path, body, base))
    params = params or {}
    if path == "/customers" and method == "GET":
        return {"data": []}
    if path == "/customers":
        return {"id": "cus_1"}
    if path == "/wallets":
        return {"data": [{"id": "wallet-propria"}]}
    if path == "/webhooks":
        return {"id": "wh_1"}
    if path == "/payments" and method == "POST":
        if body.get("installmentCount"):
            return {"id": "pay_P1", "installment": "ins_1", "status": "PENDING", "value": body["totalValue"] / body["installmentCount"], "dueDate": body["dueDate"]}
        return {"id": novo("pay"), "status": "PENDING", "value": body["value"], "dueDate": body["dueDate"], "invoiceUrl": "https://asaas/i"}
    if path == "/payments" and params.get("installment"):
        return {"data": [{"id": f"pay_P{i}", "status": "PENDING", "value": 100, "dueDate": f"2027-0{i}-10", "installmentNumber": i} for i in (1, 2, 3)], "hasMore": False}
    if path == "/subscriptions" and method == "POST":
        return {"id": "sub_1"}
    if path == "/payments" and params.get("subscription"):
        return {"data": [{"id": "pay_S1", "status": "PENDING", "value": 300, "dueDate": "2027-01-05", "subscription": "sub_1"}], "hasMore": False}
    if path.endswith("/pixQrCode"):
        return {"payload": "0002PIXSIM", "encodedImage": "iVBOR"}
    if path.endswith("/identificationField"):
        return {"identificationField": "23790.0000"}
    if method == "DELETE":
        return {"deleted": True}
    raise AssertionError((method, path))


class Req:
    headers = {"host": "app.exemplo.com"}


async def main():
    db = S.db
    S._baas = fake
    S._baas_wallet_mestre = lambda: asyncio.sleep(0, WM)
    S._baas_key = lambda c: "k-digital"
    cols = ("baas_contas", "baas_transacoes", "gestao_lanc", "cob_assinaturas", "office_clients", "offices")
    for col in cols:
        await db[col].delete_many({"office_id": OID})
    nonce = b"0" * 12
    enc = nonce + S._fin_aes().encrypt(nonce, b"k-propria", OID.encode())
    await db.offices.insert_one({"office_id": OID, "name": "TESTSIM cob", "kind": "escritorio", "created_at": S.now_utc(), "fin_asaas": {"enc": enc, "ambiente": "producao"}})
    await db.baas_contas.insert_one({"office_id": OID, "enc": b"x", "status": "APPROVED"})
    await db.office_clients.insert_one({"office_id": OID, "client_id": CID, "name": "Joana Cliente", "cpf": "52998224725", "whatsapp": "11999998888"})
    ctx = {"office_id": OID, "role": "proprietario", "user_id": "user_TESTSIM", "office": {"office_id": OID}}
    print("opcoes", await S.cob_opcoes(ctx))
    In = S.CobClienteIn
    # avulsa Pix na Conta Digital
    r = await S.cob_criar(In(client_id=CID, conta="digital", tipo="avulsa", forma="PIX", valor=150, vencimento="2027-01-10", descricao="Consulta"), Req(), ctx)
    print("avulsa", r["criadas"], r["primeira"]["copia_cola"], r["taxa_pct"])
    assert r["criadas"] == 1 and r["primeira"]["copia_cola"] == "0002PIXSIM" and r["taxa_pct"] > 0
    pay_av = r["primeira"]["asaas_id"]
    # parcelada boleto na conta própria: split + webhook
    r = await S.cob_criar(In(client_id=CID, conta="propria", tipo="parcelada", forma="BOLETO", valor=300, parcelas=3, vencimento="2027-01-10", descricao="Honorários"), Req(), ctx)
    print("parcelada", r["criadas"], r["primeira"]["linha"])
    assert r["criadas"] == 3
    post_pay = [c for c in CH if c[1] == "/payments" and c[0] == "POST" and c[2].get("installmentCount")][0]
    assert post_pay[3] == "https://api.asaas.com/v3" and post_pay[2]["split"][0]["walletId"] == WM
    o = await db.offices.find_one({"office_id": OID})
    assert o["fin_asaas"].get("wh_ok") and o["fin_asaas"].get("wh_hash")
    lancs = await db.gestao_lanc.find({"office_id": OID, "origem": "cobranca"}).to_list(10)
    print("lancamentos", sorted(l["descricao"] for l in lancs))
    assert len(lancs) == 4
    # mensal Pix
    r = await S.cob_criar(In(client_id=CID, conta="propria", tipo="mensal", forma="PIX", valor=300, vencimento="2027-01-05", descricao="Assessoria"), Req(), ctx)
    assert r["criadas"] == 1
    # mensalidade nova chegando pelo webhook
    await S._baas_evento_pagamento({"id": "pay_S2", "status": "PENDING", "value": 300, "dueDate": "2027-02-05", "subscription": "sub_1"}, "propria", OID)
    assert await db.baas_transacoes.find_one({"asaas_id": "pay_S2", "office_id": OID})
    # pagamento da parcela 2 -> baixa com "asaas"
    await S._baas_evento_pagamento({"id": "pay_P2", "status": "RECEIVED", "value": 100, "netValue": 98, "paymentDate": "2027-02-09"}, "propria", OID)
    t = await db.baas_transacoes.find_one({"asaas_id": "pay_P2"})
    lc = await db.gestao_lanc.find_one({"lanc_id": t["lanc_id"]})
    print("baixa", lc["pago_em"], lc["baixa"])
    assert lc["pago_em"] == "2027-02-09" and lc["baixa"] == "asaas"
    # evento de outro escritório não mexe
    assert await S._baas_evento_pagamento({"id": "pay_P3", "status": "RECEIVED"}, "propria", "OUTRO") is None
    # lista
    li = await S.cob_listar(CID, ctx)
    print("lista", len(li["cobrancas"]), len(li["assinaturas"]))
    assert len(li["cobrancas"]) == 6 and len(li["assinaturas"]) == 1
    # cancelar avulsa e assinatura
    await S.cob_cancelar(pay_av, ctx)
    assert (await db.baas_transacoes.find_one({"asaas_id": pay_av}))["status"] == "DELETED"
    r = await S.cob_assinatura_cancelar(li["assinaturas"][0]["assin_id"], ctx)
    print("assinatura cancelada", r)
    assert r["removidas"] == 2
    # lembrete busca o Pix quando a parcela não tem
    t = await db.baas_transacoes.find_one({"asaas_id": "pay_P3"})
    cod = await S._cob_codigos(t)
    assert cod["linha"] == "23790.0000"
    # apoio não cobra
    try:
        await S.cob_opcoes({**ctx, "role": "apoio"})
        raise SystemExit("apoio passou")
    except S.HTTPException as e:
        assert e.status_code == 403
    for col in cols:
        await db[col].delete_many({"office_id": OID})
    print("OK")

asyncio.run(main())
