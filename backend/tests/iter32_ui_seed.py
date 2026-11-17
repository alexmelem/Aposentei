# Iteration 32 UI helper: create/delete TEST_ users for referral UI (A = referrer w/ code). UI-created signups are added via "track".
import os, sys, json, uuid, requests
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/iter32_ui.json"

if sys.argv[1] == "create":
    email = f"test_iter32ui_a_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Teste123!", "name": "TEST_Iter32UI Ana"}).json()
    code = requests.get(f"{API}/referral", headers={"Authorization": f"Bearer {d['session_token']}"}).json()["code"]
    out = {"a": {"email": email, "uid": d["user"]["user_id"], "code": code}, "ui_emails": []}
    json.dump(out, open(F, "w"))
    print(json.dumps(out))
else:
    out = json.load(open(F))
    t = requests.post(f"{API}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"}).json()["session_token"]
    uids = [out["a"]["uid"]] + [u["user_id"] for u in DB.users.find({"email": {"$in": out.get("ui_emails", [])}}, {"user_id": 1})]
    for uid in uids:
        DB.notifications.delete_many({"user_id": uid})
        DB.referrals.delete_many({"friend_id": uid})
        print(uid, requests.delete(f"{API}/admin/clients/{uid}", headers={"Authorization": f"Bearer {t}"}).status_code)
