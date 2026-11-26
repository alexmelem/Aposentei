# Iter87: verifica índices novos no Mongo + tipo de expires_at (TTL só funciona com Date)
import asyncio, os
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv("/app/backend/.env")


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    for c in ["legal_messages", "med_messages", "laudo_orders", "legal_meetings", "legal_doc_requests", "lawyer_payouts", "legal_folder_links", "exam_links"]:
        idx = await db[c].index_information()
        print(c, {k: (v.get("key"), v.get("unique"), v.get("expireAfterSeconds")) for k, v in idx.items()})
    for c in ["legal_folder_links", "exam_links"]:
        d = await db[c].find_one({"expires_at": {"$exists": True}}, {"_id": 0, "expires_at": 1})
        print(c, "expires_at sample:", type((d or {}).get("expires_at")).__name__, (d or {}).get("expires_at"))
        print(c, "string expires_at count:", await db[c].count_documents({"expires_at": {"$type": "string"}}))


asyncio.run(main())
