# Iter18: insert/cleanup a BPC triage for the TEST_ user created via UI signup (pending items on home)
import asyncio, os, sys
from datetime import datetime, timezone
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv("/app/backend/.env")
EMAIL = "test_bpc_iter18@example.com"


async def main(mode):
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    u = await db.users.find_one({"email": EMAIL}, {"_id": 0, "user_id": 1})
    if not u:
        print("user not found"); return
    uid = u["user_id"]
    if mode == "insert":
        await db.triages.insert_one({"triage_id": "tri_iter18_bpc", "user_id": uid, "answers": {}, "recommended_benefit": "bpc", "created_at": datetime.now(timezone.utc).isoformat()})
        print("inserted triage for", uid)
    else:
        for col in await db.list_collection_names():
            r = await db[col].delete_many({"user_id": uid})
            if r.deleted_count:
                print(col, r.deleted_count)
        r = await db.users.delete_one({"user_id": uid})
        print("users", r.deleted_count)


asyncio.run(main(sys.argv[1]))
