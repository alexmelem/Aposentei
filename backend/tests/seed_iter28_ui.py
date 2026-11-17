# Iteration 28 UI seed: TEST_ user with accepted adhesion (no case, very old -> first admin task) + auxilio_doenca triage. Prints JSON. Use "cleanup <uid>" to remove.
import os, sys, json, uuid, requests
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
if len(sys.argv) > 2 and sys.argv[1] == "cleanup":
    uid = sys.argv[2]
    u = DB.users.find_one({"user_id": uid}, {"email": 1})
    assert u and u["email"].startswith("test_iter28ui_")
    for a in DB.adhesions.find({"user_id": uid}, {"adhesion_id": 1}):
        DB.task_done.delete_one({"task_id": f"protocolo:{a['adhesion_id']}"})
    for col in ("adhesions", "cases", "triages", "documents", "notifications", "user_sessions", "sessions", "cnis_support", "gov_credentials"):
        DB[col].delete_many({"user_id": uid})
    DB.users.delete_one({"user_id": uid})
    print("cleaned", uid); sys.exit()
email = f"test_iter28ui_{uuid.uuid4().hex[:6]}@example.com"
d = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Teste123!", "name": "TEST_Iter28 UI"}).json()
uid = d["user"]["user_id"]
aid = f"TEST_adh_{uuid.uuid4().hex[:8]}"
DB.adhesions.insert_one({"adhesion_id": aid, "user_id": uid, "with_lawyer": False, "plan": "guiado", "price": 1621.0, "installments": 12,
                         "accepted": True, "accepted_at": datetime(2020, 1, 2, tzinfo=timezone.utc), "rescinded_at": None})
DB.triages.insert_one({"triage_id": f"TEST_tri_{uuid.uuid4().hex[:8]}", "user_id": uid, "answers": {}, "recommended_benefit": "auxilio_doenca",
                       "created_at": datetime.now(timezone.utc)})
print(json.dumps({"email": email, "uid": uid, "adhesion_id": aid}))
