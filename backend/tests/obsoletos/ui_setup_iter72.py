# UI data for iteration 72: patient A (no order, /laudo tutorial+aware), patient B (paid order, consent w/ purpose), order C laudo_assinando (doctor reopen)
# Usage: python ui_setup_iter72.py setup|cleanup
import sys, json, uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
import requests
from pymongo import MongoClient

ENV = dict(l.split("=", 1) for l in Path("/app/backend/.env").read_text().splitlines() if "=" in l)
FENV = dict(l.split("=", 1) for l in Path("/app/frontend/.env").read_text().splitlines() if "=" in l)
BASE = FENV["EXPO_PUBLIC_BACKEND_URL"].strip('"').rstrip("/")
DB = MongoClient(ENV["MONGO_URL"].strip('"'))[ENV["DB_NAME"].strip('"')]
STATE = Path("/tmp/ui72.json")


def mk(t, tag):
    now = datetime.now(timezone.utc)
    em = f"test_ui72_{tag}_{t}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": em, "password": "TEST_pass123", "name": f"TEST_UI72 {tag}", "phone": "11987654321"}, timeout=30)
    r.raise_for_status()
    uid = r.json()["user"]["user_id"]
    DB.users.update_one({"user_id": uid}, {"$set": {"private_app_ack_at": now, "terms_ack_at": now, "terms_ack_version": "2026-06"}})
    return em, uid


cmd = sys.argv[1]
if cmd == "setup":
    t = uuid.uuid4().hex[:6]
    now = datetime.now(timezone.utc)
    ea, ua = mk(t, "A")
    eb, ub = mk(t, "B")
    d = DB.users.find_one({"email": "medico@aposentei.com"}, {"_id": 0, "doctor_id": 1})
    ob, oc = f"ld_testui72{t}b", f"ld_testui72{t}c"
    base = {"doctor_id": d["doctor_id"], "doctor_name": "Dr. Teste Médico", "price": 150, "created_at": now}
    DB.laudo_orders.insert_one({**base, "order_id": ob, "user_id": ub, "client_name": "TEST_UI72 B", "status": "pago", "paid_at": now - timedelta(minutes=5)})
    DB.laudo_orders.insert_one({**base, "order_id": oc, "user_id": "TEST_ui72_other", "client_name": "TEST_UI72 C", "status": "laudo_assinando", "paid_at": now - timedelta(days=1),
                                "laudo_text": "TEST considerações salvas " + "x" * 90, "laudo_final_text": "TEST resultado final salvo do laudo", "laudo_correlation": "TEST correlação salva",
                                "laudo_conclusion": "desfavoravel", "laudo_ai_used": True, "laudo_sent_at": now})
    st = {"orders": [ob, oc], "users": [ua, ub], "email_a": ea, "email_b": eb, "doctor_id": d["doctor_id"]}
    STATE.write_text(json.dumps(st))
    print(json.dumps(st))
elif cmd == "cleanup":
    st = json.loads(STATE.read_text())
    DB.med_messages.delete_many({"order_id": {"$in": st["orders"]}})
    DB.laudo_orders.delete_many({"order_id": {"$in": st["orders"]}})
    for u in st["users"]:
        DB.notifications.delete_many({"user_id": u})
        DB.user_sessions.delete_many({"user_id": u})
        DB.users.delete_one({"user_id": u})
    print("cleaned")
