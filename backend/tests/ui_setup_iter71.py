# UI data for iteration 71 (paid med order for patient chat/laudo card). Usage: python ui_setup_iter70.py setup|cleanup
import sys, json, uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
import requests
from pymongo import MongoClient

ENV = dict(l.split("=", 1) for l in Path("/app/backend/.env").read_text().splitlines() if "=" in l)
FENV = dict(l.split("=", 1) for l in Path("/app/frontend/.env").read_text().splitlines() if "=" in l)
BASE = FENV["EXPO_PUBLIC_BACKEND_URL"].strip('"').rstrip("/")
DB = MongoClient(ENV["MONGO_URL"].strip('"'))[ENV["DB_NAME"].strip('"')]
STATE = Path("/tmp/ui71.json")

cmd = sys.argv[1]
if cmd == "setup":
    t = uuid.uuid4().hex[:6]
    now = datetime.now(timezone.utc)
    em = f"test_ui71_{t}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "TEST_UI71 Paciente", "phone": "11987654321"}, timeout=30)
    r.raise_for_status()
    uid = r.json()["user"]["user_id"]
    DB.users.update_one({"user_id": uid}, {"$set": {"private_app_ack_at": now, "terms_ack_at": now, "terms_ack_version": "2026-06"}})
    d = DB.users.find_one({"email": "medico@aposentei.com"}, {"_id": 0, "doctor_id": 1})
    o1, o2 = f"ld_testui71{t}a", f"ld_testui71{t}b"
    DB.laudo_orders.insert_one({"order_id": o1, "user_id": uid, "client_name": "TEST_UI71 Paciente", "doctor_id": d["doctor_id"], "doctor_name": "Dr. Teste Médico",
                                "price": 150, "status": "pago", "paid_at": now - timedelta(minutes=5), "created_at": now})
    DB.laudo_orders.insert_one({"order_id": o2, "user_id": "TEST_ui71_other", "client_name": "TEST_UI71 Enviado", "doctor_id": d["doctor_id"], "doctor_name": "Dr. Teste Médico",
                                "price": 150, "status": "laudo_enviado", "doctor_fee": 100.0, "done_at": now, "created_at": now - timedelta(days=1)})
    st = {"orders": [o1, o2], "email": em, "user_id": uid, "token": r.json()["session_token"]}
    STATE.write_text(json.dumps(st))
    print(json.dumps(st))
elif cmd == "cleanup":
    st = json.loads(STATE.read_text())
    DB.med_messages.delete_many({"order_id": {"$in": st["orders"]}})
    DB.documents.delete_many({"med_order_id": {"$in": st["orders"]}, "user_id": st["user_id"]})
    DB.laudo_orders.delete_many({"order_id": {"$in": st["orders"]}})
    DB.notifications.delete_many({"user_id": st["user_id"]})
    DB.user_sessions.delete_many({"user_id": st["user_id"]})
    DB.users.delete_one({"user_id": st["user_id"]})
    print("cleaned")
