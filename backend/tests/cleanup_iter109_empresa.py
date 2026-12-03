# Iteração 109: apaga (por id) o usuário TEST empresa, o escritório TEST_ e o caso TEST_ criados no reteste
import os, sys, asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
EMAIL, OFFICE, CASE = sys.argv[1], sys.argv[2], sys.argv[3]


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    u = await db.users.find_one({"email": EMAIL}, {"_id": 0, "user_id": 1})
    o = await db.offices.find_one({"office_id": OFFICE}, {"_id": 0, "owner_user_id": 1, "name": 1})
    assert u and o and o["owner_user_id"] == u["user_id"] and o["name"].startswith("TEST_"), (u, o)
    uid = u["user_id"]
    for coll in await db.list_collection_names():
        n = 0
        for f in ({"case_id": CASE}, {"office_id": OFFICE}, {"user_id": uid}):
            if coll in ("audit_log",):
                continue
            n += (await db[coll].delete_many(f)).deleted_count
        if n:
            print(coll, n)

asyncio.run(main())
