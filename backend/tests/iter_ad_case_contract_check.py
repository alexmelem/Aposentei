"""Teste manual: preços do auxílio-doença, complemento no indeferido, avisos de perícia/avaliação, contrato de adesão e lembrete do desconto."""
import asyncio, os, sys, uuid, httpx
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
API = [l.split("=", 1)[1].strip().strip('"') for l in open("/app/frontend/.env") if l.startswith("EXPO_PUBLIC_BACKEND_URL")][0] + "/api"


async def user(c, db, benefit):
    email = f"TEST_{benefit}_{uuid.uuid4().hex[:5]}@teste.com"
    d = (await c.post(f"{API}/auth/signup", json={"email": email, "password": "teste123", "name": "Teste " + benefit})).json()
    uid = d["user"]["user_id"]
    await db.triages.insert_one({"triage_id": f"tri_{uuid.uuid4().hex[:8]}", "user_id": uid, "answers": {}, "recommended_benefit": benefit, "created_at": datetime.now(timezone.utc)})
    return uid, {"Authorization": f"Bearer {d['session_token']}"}


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    uids = []
    async with httpx.AsyncClient(timeout=90) as c:
        A = {"Authorization": f"Bearer {(await c.post(f'{API}/auth/login', json={'email': 'alexmelem@hotmail.com', 'password': 'Melem2003!'})).json()['session_token']}"}
        try:
            uid, H = await user(c, db, "auxilio_doenca"); uids.append(uid)
            po = (await c.get(f"{API}/plan-options", headers=H)).json()
            print("AD app:", po["options"]["app"]["label"], "| AD jurídico:", po["options"]["lawyer"]["label"])
            a = (await c.post(f"{API}/adhesion", headers=H, json={"with_lawyer": False, "accepted": True, "authorize_discount": True})).json()
            print("AD app contratado:", a["price"], a["installments"])
            docs = (await c.get(f"{API}/documents", headers=H)).json()
            print("contrato gerado:", any(d["kind"] == "contrato_adesao" for d in docs))
            # perícia
            await c.post(f"{API}/admin/clients/{uid}/case-update", headers=A, json={"status": "pericia_agendada", "when": "25/11 às 9h", "place": "Agência INSS Centro"})
            n = await db.notifications.find_one({"user_id": uid, "title": "Perícia marcada"})
            print("aviso perícia:", n and n["body"])
            await c.post(f"{API}/admin/clients/{uid}/case-update", headers=A, json={"status": "avaliacao_social_agendada", "when": "02/12 às 14h"})
            print("aviso avaliação:", bool(await db.notifications.find_one({"user_id": uid, "title": "Avaliação social marcada"})))
            # indeferido → complemento = 3242 - 1621
            await c.post(f"{API}/admin/clients/{uid}/case-update", headers=A, json={"status": "indeferido"})
            off = await db.notifications.find_one({"user_id": uid, "kind": "offer"})
            print("oferta indeferido:", off and off["body"][-120:])
            po = (await c.get(f"{API}/plan-options", headers=H)).json()
            print("upgrade:", po.get("upgrade"))
            up = (await c.post(f"{API}/adhesion", headers=H, json={"with_lawyer": True, "accepted": True, "authorize_discount": True})).json()
            print("após upgrade:", up["plan"], up["price"], up["installments"], up["upgrade_installment_value"])
            # maternidade negada pode migrar
            uid2, H2 = await user(c, db, "salario_maternidade"); uids.append(uid2)
            await c.post(f"{API}/adhesion", headers=H2, json={"with_lawyer": False, "plan": "maternidade", "accepted": True, "authorize_discount": True})
            await c.post(f"{API}/admin/clients/{uid2}/case-update", headers=A, json={"status": "indeferido"})
            po2 = (await c.get(f"{API}/plan-options", headers=H2)).json()
            print("maternidade negada upgrade:", po2.get("upgrade"), "| oferta:", await db.notifications.count_documents({"user_id": uid2, "kind": "offer"}))
            # lembrete desconto
            await db.debit_auth.insert_one({"user_id": uid2, "method": "boleto", "status": "boleto"})
            sys.path.insert(0, "/app/backend")
            import server
            await server._debit_nudge_once(); await server._debit_nudge_once()
            print("lembrete desconto:", await db.notifications.count_documents({"user_id": uid2, "title": {"$regex": "menos nas parcelas"}}), "(esperado 1)")
        finally:
            for u in uids:
                for col in ("users", "adhesions", "cases", "triages", "notifications", "documents", "user_sessions", "debit_auth", "path_choices"):
                    await db[col].delete_many({"user_id": u})


asyncio.run(main())
