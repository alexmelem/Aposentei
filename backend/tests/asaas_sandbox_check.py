"""Teste manual: cria cliente temporário, marca benefício concedido, gera 12 boletos no sandbox Asaas e limpa os dados locais."""
import asyncio, os, uuid, httpx
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
API = [l.split("=", 1)[1].strip().strip('"') for l in open("/app/frontend/.env") if l.startswith("EXPO_PUBLIC_BACKEND_URL")][0] + "/api"


def cpf():
    import random
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        n.append((s * 10 % 11) % 10)
    return "".join(map(str, n))


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    uid = f"user_asaastest_{uuid.uuid4().hex[:6]}"
    now = datetime.now(timezone.utc)
    await db.users.insert_one({"user_id": uid, "email": f"{uid}@teste.com", "name": "Teste Sandbox Asaas", "cpf": cpf(), "role": "user", "created_at": now})
    await db.adhesions.insert_one({"user_id": uid, "with_lawyer": False, "plan": "guiado", "price": 2500, "installments": 12, "accepted_at": now})
    await db.cases.insert_one({"user_id": uid, "status": "deferido", "created_at": now})
    try:
        async with httpx.AsyncClient(timeout=120) as c:
            t = (await c.post(f"{API}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"})).json()["session_token"]
            r = await c.post(f"{API}/admin/clients/{uid}/cobrar", headers={"Authorization": f"Bearer {t}"})
            print("cobrar", r.status_code)
            d = r.json()
            pays = d.get("payments", [])
            print("mode", d.get("mode"), "customer", d.get("asaas_customer_id"), "parcelas", len(pays))
            for p in pays[:2]:
                print(p["asaas_payment_id"], p["value"], p["due_date"], bool(p.get("digitable_line")), p.get("bank_slip_url"))
    finally:
        for col in ("users", "adhesions", "cases", "billings", "notifications"):
            await db[col].delete_many({"user_id": uid})


asyncio.run(main())
