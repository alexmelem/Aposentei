# Lista (ou apaga com --delete, por id) os usuários test_emp_* criados na iteração 108 e seus escritórios TEST_
import os, sys, asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    users = await db.users.find({"email": {"$regex": r"^test_emp_[0-9a-f]{8}@exemplo\.com$|^test_ui108_[0-9a-f]{6}@exemplo\.com$"}}, {"_id": 0, "user_id": 1, "email": 1}).to_list(50)
    ids = [u["user_id"] for u in users]
    offices = await db.offices.find({"owner_user_id": {"$in": ids}}, {"_id": 0}).to_list(50) if ids else []
    print("users:", users)
    print("offices:", [(o.get("office_id"), o.get("name"), o.get("kind"), o.get("owner_user_id")) for o in offices])
    if "--delete" in sys.argv and ids:
        oids = [o["office_id"] for o in offices]
        print("del members", (await db.office_members.delete_many({"office_id": {"$in": oids}})).deleted_count if oids else 0)
        print("del offices", (await db.offices.delete_many({"office_id": {"$in": oids}})).deleted_count if oids else 0)
        print("del sessions", (await db.user_sessions.delete_many({"user_id": {"$in": ids}})).deleted_count)
        print("del users", (await db.users.delete_many({"user_id": {"$in": ids}})).deleted_count)

asyncio.run(main())
