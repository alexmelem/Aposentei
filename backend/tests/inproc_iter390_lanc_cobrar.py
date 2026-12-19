# Iter390 in-process (server._baas MONKEYPATCHED, no Asaas call): charge from a Financeiro lanc -> cobranca saved, split uses admin fee,
# overdue -> due tomorrow, CD-19 second charge, CANCELLED allows new charge, webhook CONFIRMED auto-baixa. Run: python inproc_iter390_lanc_cobrar.py
import asyncio, sys, uuid, secrets
from datetime import datetime, timedelta
sys.path.insert(0, '/app/backend')
import server as S
from fastapi import HTTPException

calls = []
async def fake(method, path, key, body=None, params=None):
    calls.append((method, path, body))
    if path == "/wallets": return {"data": [{"id": "master-wallet-TEST"}]}
    if path == "/customers" and method == "GET": return {"data": []}
    if path == "/customers": return {"id": "cus_TEST"}
    if path == "/payments": return {"id": f"pay_TEST_{uuid.uuid4().hex[:6]}", "status": "PENDING", "invoiceUrl": "https://inv", "bankSlipUrl": "https://slip"}
    if path.endswith("/pixQrCode"): return {"encodedImage": "AAA", "payload": "000201PIX"}
    if path.endswith("/identificationField"): return {"identificationField": "23790.0000"}
    return {}
S._baas = fake
res = {}

async def main():
    oid = f"of_TEST_i390_{uuid.uuid4().hex[:6]}"
    ctx = {"office_id": oid, "role": "proprietario", "user_id": "u_TEST", "office": {"kind": "escritorio"}}
    g0 = await S.db.app_settings.find_one({"key": "baas"}, {"_id": 0}) or {}
    n = secrets.token_bytes(12)
    enc = n + S._fin_aes().encrypt(n, b"$aact_fake", ("baas:" + oid).encode())
    try:
        await S.db.app_settings.update_one({"key": "baas"}, {"$set": {"taxa_pct": 3.5}}, upsert=True)
        await S.db.baas_contas.insert_one({"office_id": oid, "asaas_id": "acc_TEST", "enc": enc, "status": "APPROVED", "nome": "T"})
        await S.db.office_clients.insert_one({"office_id": oid, "client_id": "oc_TEST390", "name": "TEST Empresa", "cpf": "529.982.247-25", "cnpj": "11.222.333/0001-81"})
        await S.db.gestao_lanc.insert_one({"office_id": oid, "lanc_id": "gl_TEST390", "tipo": "receber", "descricao": "Honorários", "valor": 300.0, "vencimento": "2026-11-01", "pago_em": None, "removido_em": None, "client_id": "oc_TEST390"})
        r = await S.gest_lanc_cobrar("gl_TEST390", S.LancCobrarIn(forma="BOLETO"), ctx)
        pay = [c[2] for c in calls if c[1] == "/payments"][-1]
        cust = [c for c in calls if c[1] == "/customers" and c[0] == "GET"][-1]
        tom = (datetime.now(S.TZ).date() + timedelta(days=1)).isoformat()
        res["due_tomorrow"] = pay["dueDate"] == tom
        res["split_admin_fee"] = pay.get("split") == [{"walletId": "master-wallet-TEST", "percentualValue": 3.5}]
        res["cnpj_preferred"] = cust[3] if len(cust) > 3 else None
        res["boleto"] = r.get("boleto")
        l = await S.db.gestao_lanc.find_one({"lanc_id": "gl_TEST390"})
        res["lanc_cob"] = {k: l["cobranca"].get(k) for k in ("forma", "status", "linha", "pdf", "link")}
        t = await S.db.baas_transacoes.find_one({"office_id": oid})
        res["tx_lanc_id"] = t.get("lanc_id"); res["tx_taxa"] = t.get("taxa_pct")
        try:
            await S.gest_lanc_cobrar("gl_TEST390", S.LancCobrarIn(forma="PIX"), ctx); res["cd19"] = "ALLOWED"
        except HTTPException as e: res["cd19"] = e.detail["codigo"]
        await S.db.gestao_lanc.update_one({"lanc_id": "gl_TEST390"}, {"$set": {"cobranca.status": "CANCELLED"}})
        r2 = await S.gest_lanc_cobrar("gl_TEST390", S.LancCobrarIn(forma="PIX"), ctx)
        res["recharge_after_cancel_pix"] = r2["pix"]["copia_cola"]
        class Req:
            headers = {"asaas-access-token": S.os.environ.get("ASAAS_WEBHOOK_TOKEN", "")}
            async def json(self): return {"id": "evt_TEST_i390", "event": "PAYMENT_CONFIRMED", "payment": {"id": r2["id"], "status": "CONFIRMED", "clientPaymentDate": "2026-12-17"}}
        await S.baas_webhook(Req())
        l = await S.db.gestao_lanc.find_one({"lanc_id": "gl_TEST390"})
        res["baixa"] = (l["pago_em"], l.get("baixa"), l["cobranca"]["status"])
        # apoio role blocked
        try:
            await S.gest_lanc_cobrar("gl_TEST390", S.LancCobrarIn(forma="PIX"), {**ctx, "role": "apoio"}); res["apoio"] = "ALLOWED"
        except HTTPException as e: res["apoio"] = e.status_code
    finally:
        for col in ["baas_contas", "baas_transacoes", "office_clients", "gestao_lanc"]: await S.db[col].delete_many({"office_id": oid})
        await S.db.baas_eventos.delete_one({"event_id": "evt_TEST_i390"})
        restore = {"taxa_pct": g0["taxa_pct"]} if "taxa_pct" in g0 else {}
        await S.db.app_settings.update_one({"key": "baas"}, {"$set": restore, "$unset": {"wallet_mestre": ""}} if restore else {"$unset": {"wallet_mestre": "", "taxa_pct": ""}})
        if g0.get("wallet_mestre"):
            await S.db.app_settings.update_one({"key": "baas"}, {"$set": {"wallet_mestre": g0["wallet_mestre"]}})
    for k, v in res.items(): print(k, "=>", v)

asyncio.run(main())
