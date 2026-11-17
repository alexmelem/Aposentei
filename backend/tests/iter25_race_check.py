# Iteration 25: concurrent POST /rescission (fine 0) -> should create exactly 1 rescission
import os, uuid, requests, concurrent.futures as cf
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
d = requests.post(f"{API}/auth/signup", json={"email": f"test_iter25_race_{uuid.uuid4().hex[:6]}@example.com", "password": "Teste123!", "name": "TEST_Iter25 race"}).json()
uid = d["user"]["user_id"]; h = {"Authorization": f"Bearer {d['session_token']}"}
DB.adhesions.insert_one({"adhesion_id": f"TEST_adh_{uuid.uuid4().hex[:8]}", "user_id": uid, "price": 1000.0, "plan": "app", "accepted_at": datetime.now(timezone.utc) - timedelta(days=1)})
with cf.ThreadPoolExecutor(6) as ex:
    rs = list(ex.map(lambda _: requests.post(f"{API}/rescission", headers=h, json={"confirm": True}).status_code, range(6)))
print("codes", rs, "rescissions", DB.rescissions.count_documents({"user_id": uid}), "notifs", DB.notifications.count_documents({"user_id": uid, "title": "Rescisão registrada"}))
print("UID", uid)
