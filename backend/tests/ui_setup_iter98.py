# Iteration 98 UI setup: creates a TEST_ user and strips it to login-only fields (simulates the legacy purge). "clean <uid>" deletes it.
import sys, uuid, requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
B = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0].rstrip('/') + "/api"
KEEP = {"_id", "user_id", "email", "password_hash", "provider", "role", "created_at", "apple_sub", "google_sub", "is_demo"}
if sys.argv[1] == "create":
    email = f"test_purgedui_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{B}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": "TEST_Purged UI", "phone": "11987654321", "accept_terms": True}).json()
    uid = r["user"]["user_id"]
    u = db.users.find_one({"user_id": uid})
    db.users.update_one({"user_id": uid}, {"$unset": {k: "" for k in u if k not in KEEP}})
    print(email, uid)
else:
    uid = sys.argv[2]
    for n in db.list_collection_names():
        if not n.startswith("system."):
            db[n].delete_many({"user_id": uid})
    print("cleaned", uid)
