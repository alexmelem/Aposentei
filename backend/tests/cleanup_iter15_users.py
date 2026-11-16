# Cleanup for iteration 15: remove only the TEST users created by this run (by exact email -> user_id)
import os, asyncio
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv("/app/backend/.env")
EMAILS = ["test_plan1794861792@teste.com", "test_plan21794861939@teste.com"]


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    for em in EMAILS:
        u = await db.users.find_one({"email": {"$in": [em, em.replace("test_", "TEST_")]}}, {"_id": 0, "user_id": 1, "email": 1})
        if not u:
            print("not found", em); continue
        uid = u["user_id"]
        for col in await db.list_collection_names():
            if col == "users":
                continue
            r = await db[col].delete_many({"user_id": uid})
            if r.deleted_count:
                print(col, r.deleted_count)
        r = await db.users.delete_one({"user_id": uid})
        print("deleted user", u["email"], r.deleted_count)

asyncio.run(main())
