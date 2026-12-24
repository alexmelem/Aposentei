"""Read-only: pending rateios / repasses (to know whether POST /fechar affects real data)."""
import os, asyncio
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
load_dotenv('/app/backend/.env')
db = AsyncIOMotorClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]


async def main():
    print("pending rateios:", await db.rateios.count_documents({"status": "aguardando_nf", "repasse_id": None}))
    print("pending codes:", await db.rateios.distinct("code", {"status": "aguardando_nf", "repasse_id": None}))
    print("repasses:", await db.parceiro_repasses.count_documents({}))
    print("repasse codes:", await db.parceiro_repasses.distinct("code"))
    u = await db.users.find_one({"email": "teste@inssfacil.com"}, {"_id": 0, "user_id": 1, "promo_code": 1})
    print("teste user:", u)
    print("idx repasses:", list((await db.parceiro_repasses.index_information()).keys()))
    print("idx teste_links:", list((await db.teste_links.index_information()).keys()))
    print("teste_links sem curto:", await db.teste_links.count_documents({"curto": {"$exists": False}}))
asyncio.run(main())
