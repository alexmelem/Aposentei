"""Teste manual: 10% de desconto no débito automático (sem chamar o Asaas) e oferta de Apoio Jurídico quando o INSS pede documentos/nega."""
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
    uid = f"user_disc_{uuid.uuid4().hex[:6]}"
    now = datetime.now(timezone.utc)
    await db.users.insert_one({"user_id": uid, "email": f"{uid}@teste.com", "name": "Teste Desconto", "cpf": "52998224725", "role": "user", "created_at": now})
    await db.adhesions.insert_one({"user_id": uid, "with_lawyer": False, "plan": "guiado", "price": 2500, "installments": 12, "accepted_at": now})
    await db.cases.insert_one({"user_id": uid, "status": "deferido", "created_at": now})
    await db.debit_auth.insert_one({"user_id": uid, "method": "prevsempre", "status": "pendente"})
    captured = []

    async def fake_charge(u, cust, kind, num, v, due, desc, base):
        captured.append((v, desc))
        return {"asaas_payment_id": f"fake_{num}", "kind": kind, "installment_number": num, "value": v, "due_date": due, "description": desc, "status": "PENDING"}
    server._make_charge = fake_charge
    server._asaas_on = lambda: False
    admin = {"email": "alexmelem@hotmail.com", "role": "admin"}
    try:
        await server.admin_bill_plan(uid, Req(), admin)
        total = round(sum(v for v, _ in captured), 2)
        print("parcelas", len(captured), "total", total, "esperado 2250.0 →", total == 2250.0, "|", captured[0][1])
        # oferta: exigencia e depois indeferido (1 vez cada); repetir exigencia não duplica
        for st in ("exigencia", "exigencia", "indeferido"):
            await server.admin_case_update(uid, server.CaseUpdateIn(status=st), admin)
        offers = await db.notifications.count_documents({"user_id": uid, "kind": "offer"})
        n = await db.notifications.find_one({"user_id": uid, "kind": "offer"})
        print("ofertas", offers, "(esperado 2)", "|", n["body"][:140])
        await db.adhesions.update_one({"user_id": uid}, {"$set": {"with_lawyer": True}})
        await db.cases.update_one({"user_id": uid}, {"$set": {"offers_sent": []}})
        await server.admin_case_update(uid, server.CaseUpdateIn(status="exigencia"), admin)
        print("com advogado, ofertas continuam", await db.notifications.count_documents({"user_id": uid, "kind": "offer"}), "(esperado 2)")
    finally:
        for col in ("users", "adhesions", "cases", "debit_auth", "billings", "notifications"):
            await db[col].delete_many({"user_id": uid})


asyncio.run(main())
