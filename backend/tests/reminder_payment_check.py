"""Teste manual: lembrete de reunião (1h antes) e agradecimento de parcela paga via webhook Asaas."""
import asyncio, os, uuid, httpx, subprocess
from datetime import datetime, timezone, timedelta
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
API = [l.split("=", 1)[1].strip().strip('"') for l in open("/app/frontend/.env") if l.startswith("EXPO_PUBLIC_BACKEND_URL")][0] + "/api"


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    u = await db.users.find_one({"email": "teste@inssfacil.com"})
    uid = u["user_id"]
    aid = f"apt_remtest_{uuid.uuid4().hex[:6]}"
    pid = f"pay_test_{uuid.uuid4().hex[:6]}"
    now = datetime.now(timezone.utc)
    await db.appointments.insert_one({"appointment_id": aid, "user_id": uid, "lawyer_name": "Dra. Teste", "scheduled_at": now + timedelta(minutes=40),
                                      "status": "confirmado", "meet_link": "https://meet.jit.si/INSSFacil-teste", "created_at": now})
    uid2 = f"user_paytest_{uuid.uuid4().hex[:6]}"
    await db.billings.insert_one({"user_id": uid2, "mode": "asaas", "payments": [{"asaas_payment_id": pid, "installment_number": 3, "value": 208.33, "status": "PENDING"}]})
    try:
        subprocess.run(["sudo", "supervisorctl", "restart", "backend"], check=True)
        await asyncio.sleep(12)
        a = await db.appointments.find_one({"appointment_id": aid})
        print("lembrete enviado:", bool(a.get("reminder_sent_at")))
        print("aviso lembrete:", await db.notifications.count_documents({"user_id": uid, "title": "Sua reunião começa em 1 hora"}))
        async with httpx.AsyncClient(timeout=30) as c:
            h = {"asaas-access-token": os.environ["ASAAS_WEBHOOK_TOKEN"]}
            for i in range(2):  # 2 eventos diferentes -> só 1 agradecimento
                ev = "PAYMENT_RECEIVED" if i == 0 else "PAYMENT_CONFIRMED"
                r = await c.post(f"{API}/webhooks/asaas", headers=h, json={"id": f"evt_{uuid.uuid4().hex[:8]}", "event": ev, "payment": {"id": pid, "status": "RECEIVED"}})
                print("webhook", r.status_code)
        n = await db.notifications.find_one({"user_id": uid2})
        print("agradecimentos:", await db.notifications.count_documents({"user_id": uid2}), n and n["body"])
    finally:
        await db.appointments.delete_one({"appointment_id": aid})
        await db.billings.delete_one({"user_id": uid2})
        await db.notifications.delete_many({"$or": [{"user_id": uid2}, {"user_id": uid, "title": "Sua reunião começa em 1 hora"}]})


asyncio.run(main())
