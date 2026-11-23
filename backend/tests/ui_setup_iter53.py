# UI data for iteration 53 (split report + pay-later client). Usage: python ui_setup_iter53.py setup|cleanup
import sys, json, uuid
from datetime import datetime, timezone
from pathlib import Path
import requests
from pymongo import MongoClient

ENV = dict(l.split("=", 1) for l in Path("/app/backend/.env").read_text().splitlines() if "=" in l)
FENV = dict(l.split("=", 1) for l in Path("/app/frontend/.env").read_text().splitlines() if "=" in l)
BASE = FENV["EXPO_PUBLIC_BACKEND_URL"].strip('"').rstrip("/")
DB = MongoClient(ENV["MONGO_URL"].strip('"'))[ENV["DB_NAME"].strip('"')]
STATE = Path("/tmp/ui53.json")

cmd = sys.argv[1]
if cmd == "setup":
    t = uuid.uuid4().hex[:6]
    now = datetime.now(timezone.utc)
    orders = [f"TEST_lo_ui53_{t}_{i}" for i in range(2)]
    DB.laudo_orders.insert_one({"order_id": orders[0], "user_id": "TEST_user", "status": "medico_pago", "price": 300.0, "doctor_fee": 200.0, "paid_at": now, "doctor_paid_at": now, "created_at": now})
    DB.laudo_orders.insert_one({"order_id": orders[1], "user_id": "TEST_user", "status": "laudo_enviado", "price": 250.0, "doctor_fee": 150.0, "paid_at": now, "created_at": now})
    payouts = [f"TEST_lp_ui53_{t}_{i}" for i in range(2)]
    DB.lawyer_payouts.insert_one({"payout_id": payouts[0], "lawyer_id": "TEST_law", "kind": "TEST_manual", "ref": payouts[0], "status": "pago", "value": 100.0, "paid_at": now, "label": "TEST_", "created_at": now})
    DB.lawyer_payouts.insert_one({"payout_id": payouts[1], "lawyer_id": "TEST_law", "kind": "TEST_manual", "ref": payouts[1], "status": "a_pagar", "value": 80.0, "label": "TEST_", "created_at": now})
    em = f"test_ui53_{t}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "TEST_UI53"}, timeout=30)
    r.raise_for_status()
    st = {"orders": orders, "payouts": payouts, "email": em, "user_id": r.json()["user"]["user_id"]}
    STATE.write_text(json.dumps(st))
    print(json.dumps(st))
elif cmd == "cleanup":
    st = json.loads(STATE.read_text())
    print(DB.laudo_orders.delete_many({"order_id": {"$in": st["orders"]}}).deleted_count,
          DB.lawyer_payouts.delete_many({"payout_id": {"$in": st["payouts"]}}).deleted_count,
          DB.users.delete_one({"user_id": st["user_id"]}).deleted_count,
          DB.user_sessions.delete_many({"user_id": st["user_id"]}).deleted_count)
