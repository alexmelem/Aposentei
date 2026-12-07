# UI setup/cleanup iter 76: cliente TEST do Plano Jurídico SEM advogado (para designar via admin). Uso: python ui_setup_iter76.py setup|cleanup
import json, re, sys, uuid
from datetime import datetime, timezone
import requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
B = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0].rstrip('/') + "/api"
F = "/tmp/ui76.json"

if sys.argv[1] == "setup":
    t = uuid.uuid4().hex[:6]
    email = f"test_ui76_{t}@example.com"
    p = requests.post(f"{B}/auth/signup", json={"email": email, "password": "TEST_pass123", "name": "TEST_UI76 Juridico", "phone": "11987654321"}).json()
    uid = p["user"]["user_id"]
    now = datetime.now(timezone.utc)
    db.users.update_one({"user_id": uid}, {"$set": {"cpf": "11144477735", "private_app_ack_at": now, "terms_ack_at": now, "legal_terms_at": now}})
    db.adhesions.insert_one({"adhesion_id": f"adh_ui76{t}", "user_id": uid, "with_lawyer": True, "rescinded_at": None, "accepted_at": now, "installments": 12, "accepted": True, "price": 0})
    json.dump({"uid": uid, "email": email, "pw": "TEST_pass123"}, open(F, "w"))
    print(uid, email)
else:
    d = json.load(open(F))
    u = d["uid"]
    for c in ("adhesions", "legal_messages", "legal_meetings", "support_messages", "notifications", "user_sessions", "appointments", "documents", "triages"):
        db[c].delete_many({"user_id": u})
    db.users.delete_one({"user_id": u})
    admins = [a["user_id"] for a in db.users.find({"role": "admin"}, {"user_id": 1})]
    db.notifications.delete_many({"user_id": {"$in": admins}, "title": "Designar advogado", "body": {"$regex": re.escape(d["email"])}})
    print("cleaned", u)
