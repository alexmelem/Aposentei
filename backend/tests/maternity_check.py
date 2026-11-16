"""Teste manual: plano do salário-maternidade (1 salário mínimo, sem oferta de Apoio Jurídico)."""
import asyncio, os, uuid, httpx
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
API = [l.split("=", 1)[1].strip().strip('"') for l in open("/app/frontend/.env") if l.startswith("EXPO_PUBLIC_BACKEND_URL")][0] + "/api"


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    email = f"TEST_mat_{uuid.uuid4().hex[:6]}@teste.com"
    async with httpx.AsyncClient(timeout=60) as c:
        r = await c.post(f"{API}/auth/signup", json={"email": email, "password": "teste123", "name": "Mãe Teste"})
        d = r.json(); t = d.get("session_token") or d.get("token"); uid = d["user"]["user_id"]
        H = {"Authorization": f"Bearer {t}"}
        try:
            await db.triages.insert_one({"triage_id": f"tri_{uuid.uuid4().hex[:8]}", "user_id": uid, "answers": {}, "recommended_benefit": "salario_maternidade", "created_at": datetime.now(timezone.utc)})
            tl = (await c.get(f"{API}/triage/latest", headers=H)).json()
            print("benefício:", tl["recommended_benefit"], "|", tl["benefit_name"])
            a = (await c.post(f"{API}/adhesion", headers=H, json={"with_lawyer": False, "plan": "maternidade", "accepted": True, "authorize_discount": True})).json()
            print("plano", a["plan"], "preço", a["price"], "parcelas", a["installments"], "valor", a["installment_value"])
            up = (await c.post(f"{API}/adhesion", headers=H, json={"with_lawyer": True, "accepted": True, "authorize_discount": True})).json()
            print("tentar mudar p/ jurídico mantém:", up["plan"])
            admin_t = (await c.post(f"{API}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"})).json()["session_token"]
            await c.post(f"{API}/admin/clients/{uid}/case-update", headers={"Authorization": f"Bearer {admin_t}"}, json={"status": "exigencia"})
            print("ofertas de jurídico:", await db.notifications.count_documents({"user_id": uid, "kind": "offer"}), "(esperado 0)")
        finally:
            for col in ("users", "adhesions", "cases", "triages", "notifications", "documents", "user_sessions"):
                await db[col].delete_many({"user_id": uid})


asyncio.run(main())
