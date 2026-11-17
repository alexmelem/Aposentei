# Iteration 25 UI seed: TEST_ users with a real adhesion (POST /adhesion), optional backdated accepted_at. Prints JSON.
import os, sys, json, uuid, requests
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
out = {}
for tag, days in (("ui0", 1), ("ui30", 10)):
    email = f"test_iter25_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Teste123!", "name": f"TEST_Iter25 {tag}"}).json()
    uid = d["user"]["user_id"]
    h = {"Authorization": f"Bearer {d['session_token']}"}
    DB.triages.insert_one({"triage_id": f"TEST_tri_{uuid.uuid4().hex[:8]}", "user_id": uid, "answers": {"sexo": "M"}, "recommended_benefit": "bpc",
                           "ai_result": {"benefit_key": "bpc", "elegivel": True}, "created_at": datetime.now(timezone.utc)})
    r = requests.post(f"{API}/adhesion", headers=h, json={"with_lawyer": False, "accepted": True, "authorize_discount": True})
    DB.adhesions.update_one({"user_id": uid}, {"$set": {"accepted_at": datetime.now(timezone.utc) - timedelta(days=days)}})
    out[tag] = {"email": email, "uid": uid, "adh": r.status_code, "price": r.json().get("price") if r.ok else r.text}
print(json.dumps(out))
