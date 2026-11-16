# Cleanup iter17: remove stale next_appointment created by UI test on Maria Teste case (status already reverted to deferido)
import os, asyncio
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
load_dotenv("/app/backend/.env")
async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    r = await db.cases.update_one({"user_id": "user_94386dca59e2", "next_appointment.when": "TEST_ 25/11 às 9h"}, {"$unset": {"next_appointment": ""}})
    print("unset next_appointment:", r.modified_count)
asyncio.run(main())
