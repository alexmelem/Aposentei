"""Teste manual: pendências do BPC, documentos por benefício, cartão com 10% (Asaas simulado) e dados do contrato."""
import asyncio, os, sys, uuid
from datetime import datetime, timezone

sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
import server  # noqa: E402


class Req:
    headers = {"host": "teste.local"}


async def main():
    db = server.db
    uid = f"user_bpc_{uuid.uuid4().hex[:6]}"
    u = {"user_id": uid, "email": f"{uid}@teste.com", "name": "Teste BPC", "cpf": "52998224725", "role": "user"}
    await db.users.insert_one({**u, "created_at": datetime.now(timezone.utc)})
    await db.triages.insert_one({"triage_id": f"tri_{uuid.uuid4().hex[:8]}", "user_id": uid, "answers": {}, "recommended_benefit": "bpc", "created_at": datetime.now(timezone.utc)})
    try:
        print("pendências:", [p["key"] for p in await server.pending_items(u)])
        print("docs BPC:", (await server.benefit_docs(u))["documents"][:2])
        await db.documents.insert_one({"doc_id": "d1", "user_id": uid, "kind": "cadunico"})
        await db.gov_credentials.insert_one({"user_id": uid})
        print("pendências depois:", await server.pending_items(u))
        # cartão
        await db.billings.insert_one({"user_id": uid, "asaas_customer_id": "cus_x", "payments": [{"asaas_payment_id": "pay_old", "installment_number": 1, "value": 208.33, "status": "PENDING", "due_date": "2027-01-10", "description": "Parcela 1/12"}]})
        calls = []

        async def fake(method, path, body=None, params=None):
            calls.append((method, path, body and body.get("billingType"), body and body.get("value")))
            return {"id": "pay_card", "status": "PENDING", "invoiceUrl": "https://asaas/i/pay_card", "dueDate": "2027-01-10", "value": body and body.get("value")}
        server._asaas = fake
        server._asaas_on = lambda: True
        r = await server.pay_with_card("pay_old", Req(), u)
        b = await db.billings.find_one({"user_id": uid})
        print("cartão:", r, "| chamadas:", calls, "| parcela:", b["payments"][0]["installment_number"], b["payments"][0]["billing_type"])
        cfg = await server._get_config()
        cfg.update({"_price": 2500, "_n": 12, "_plan": "guiado"})
        kind, title, paras = server._contract_text(u, cfg, "BPC", False)
        print("contrato:", paras[1])
    finally:
        for col in ("users", "triages", "documents", "gov_credentials", "billings"):
            await db[col].delete_many({"user_id": uid})


asyncio.run(main())
