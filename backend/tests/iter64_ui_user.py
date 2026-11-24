# Iteration 64 UI setup: creates a TEST_ user via signup and unsets phone (simulates social login without phone). Prints email/user_id.
import os, uuid, asyncio, requests
from dotenv import load_dotenv; load_dotenv("/app/backend/.env")
from motor.motor_asyncio import AsyncIOMotorClient
B = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    email = f"TEST_it64ui_{uuid.uuid4().hex[:6]}@exemplo.com"
    r = requests.post(f"{B}/api/auth/signup", json={"email": email, "password": "teste123", "name": "TEST Sem Telefone", "phone": "91988887777"})
    uid = r.json()["user"]["user_id"]
    await db.users.update_one({"user_id": uid}, {"$unset": {"phone": "", "whatsapp": ""}})
    print(email, uid)
asyncio.run(main())
