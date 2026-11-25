# UI setup/cleanup iter 75: cliente TEST com Plano Jurídico sem termo aceito. Uso: python ui_setup_iter75.py setup|cleanup
import json, sys, uuid
from datetime import datetime, timezone
import requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
B = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0].rstrip('/') + "/api"
F = "/tmp/ui75.json"

if sys.argv[1] == "setup":
    t = uuid.uuid4().hex[:6]
    email = f"test_ui75_{t}@example.com"
    p = requests.post(f"{B}/auth/signup", json={"email": email, "password": "TEST_pass123", "name": "TEST_UI75 Juridico", "phone": "11987654321"}).json()
    uid = p["user"]["user_id"]
    db.users.update_one({"user_id": uid}, {"$set": {"responsible_lawyer_id": "lw_carlos_mendes", "responsible_lawyer_name": "Carlos Mendes", "private_app_ack_at": datetime.now(timezone.utc), "terms_ack_at": datetime.now(timezone.utc)}})
    db.adhesions.insert_one({"adhesion_id": f"adh_ui75{t}", "user_id": uid, "with_lawyer": True, "rescinded_at": None, "accepted_at": datetime.now(timezone.utc), "installments": 12, "accepted": True, "price": 0})
    q = requests.post(f"{B}/auth/signup", json={"email": f"test_ui75p_{t}@example.com", "password": "TEST_pass123", "name": "TEST_UI75 Plain", "phone": "11987654321"}).json()
    db.users.update_one({"user_id": q["user"]["user_id"]}, {"$set": {"private_app_ack_at": datetime.now(timezone.utc), "terms_ack_at": datetime.now(timezone.utc)}})
    json.dump({"uid": uid, "email": email, "pw": "TEST_pass123", "puid": q["user"]["user_id"], "pemail": f"test_ui75p_{t}@example.com"}, open(F, "w"))
    print(uid, email)
else:
    d = json.load(open(F))
    for u in [d["uid"], d.get("puid")]:
      if not u: continue
      for c in ("adhesions", "legal_messages", "legal_meetings", "support_messages", "notifications", "user_sessions", "appointments", "documents", "triages"):
        db[c].delete_many({"user_id": u})
      db.users.delete_one({"user_id": u})
      print("cleaned", u)
