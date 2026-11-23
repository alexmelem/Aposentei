# UI test data setup/cleanup for iteration 48 (cancel/refund/fee). Usage: python ui_setup_iter48.py setup|cleanup|show
import sys, uuid, json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import requests
from pymongo import MongoClient

ENV = dict(l.split("=", 1) for l in Path("/app/backend/.env").read_text().splitlines() if "=" in l)
DB = MongoClient(ENV["MONGO_URL"].strip('"'))[ENV["DB_NAME"].strip('"')]
BASE = [l.split("=", 1)[1] for l in Path("/app/frontend/.env").read_text().splitlines() if l.startswith("EXPO_PUBLIC_BACKEND_URL=")][0].strip('"').rstrip("/")
STATE = Path("/tmp/ui48.json")
BRT = ZoneInfo("America/Sao_Paulo")
AVAIL = [{"weekday": 0, "start": "08:00", "end": "10:00"}, {"weekday": 2, "start": "14:00", "end": "16:00"}]


def signup(tag):
    email = f"test_ui48_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": f"TEST_{tag} Souza"}, timeout=30).json()
    requests.post(f"{BASE}/api/me/private-ack", headers={"Authorization": f"Bearer {d['session_token']}"}, timeout=30)
    return email, d["user"]["user_id"]


def order(uid, name, when):
    oid = f"ld_TEST_ui48{uuid.uuid4().hex[:4]}"
    DB.laudo_orders.insert_one({"order_id": oid, "user_id": uid, "client_name": name, "doctor_id": "dr_c51d8b2a49", "doctor_name": "Dr. Teste Médico", "price": 150.0,
                                "doctor_fee": 100.0, "asaas_payment_id": f"demo_TEST_{oid}", "invoice_url": None, "status": "agendado",
                                "scheduled_at": when, "google_event_id": None, "created_at": datetime.now(timezone.utc)})
    return oid


if sys.argv[1] == "setup":
    today = datetime.now(BRT).date()
    far = today + timedelta(days=14)
    while far.weekday() != 0:
        far += timedelta(days=1)
    tom = today + timedelta(days=1)
    ea, ua = signup("UiOk")
    eb, ub = signup("UiClosed")
    oa = order(ua, "TEST_UiOk Souza", datetime(far.year, far.month, far.day, 9, 0, tzinfo=BRT).astimezone(timezone.utc))
    ob = order(ub, "TEST_UiClosed Souza", datetime(tom.year, tom.month, tom.day, 23, 0, tzinfo=BRT).astimezone(timezone.utc))
    out = {"a": {"email": ea, "uid": ua, "order": oa}, "b": {"email": eb, "uid": ub, "order": ob}}
    STATE.write_text(json.dumps(out))
    print(json.dumps(out))
elif sys.argv[1] == "show":
    st = json.loads(STATE.read_text())
    for k in ("a", "b"):
        print(k, DB.laudo_orders.find_one({"order_id": st[k]["order"]}, {"_id": 0, "status": 1, "scheduled_at": 1, "doctor_fee": 1, "cancelled_by": 1}))
else:
    st = json.loads(STATE.read_text())
    for k in ("a", "b"):
        DB.laudo_orders.delete_one({"order_id": st[k]["order"]})
        DB.users.delete_one({"user_id": st[k]["uid"]})
        DB.user_sessions.delete_many({"user_id": st[k]["uid"]})
        DB.notifications.delete_many({"user_id": st[k]["uid"]})
    DB.notifications.delete_many({"user_id": "user_9fbdf74ced59", "body": {"$regex": "TEST_Ui"}})
    DB.doctors.update_one({"doctor_id": "dr_c51d8b2a49"}, {"$set": {"availability": AVAIL}})
    print("cleaned")
