# UI test data setup/cleanup for iteration 47 (TEST_ users only). Usage: python ui_setup_iter47.py setup|cleanup
import sys, uuid, json
from datetime import datetime, timezone, timedelta
from pathlib import Path
import requests
from pymongo import MongoClient

ENV = dict(l.split("=", 1) for l in Path("/app/backend/.env").read_text().splitlines() if "=" in l)
DB = MongoClient(ENV["MONGO_URL"].strip('"'))[ENV["DB_NAME"].strip('"')]
BASE = [l.split("=", 1)[1] for l in Path("/app/frontend/.env").read_text().splitlines() if l.startswith("EXPO_PUBLIC_BACKEND_URL=")][0].strip('"').rstrip("/")
STATE = Path("/tmp/ui47.json")


def signup(tag):
    email = f"test_ui47_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": f"TEST_{tag} Souza"}, timeout=30).json()
    requests.post(f"{BASE}/api/me/private-ack", headers={"Authorization": f"Bearer {d['session_token']}"}, timeout=30)
    return email, d["session_token"], d["user"]["user_id"]


if sys.argv[1] == "setup":
    out = {}
    e1, t1, u1 = signup("NoCase")
    out["nocase"] = {"email": e1, "uid": u1}
    e2, t2, u2 = signup("UiLaudo")
    dr = DB.doctors.find_one({"email": "medico@aposentei.com"})
    oid = f"ld_TEST_ui47{uuid.uuid4().hex[:4]}"
    DB.laudo_orders.insert_one({"order_id": oid, "user_id": u2, "client_name": "TEST_UiLaudo Souza", "doctor_id": dr["doctor_id"], "doctor_name": dr["name"], "price": 150.0,
                                "doctor_fee": 100.0, "asaas_payment_id": "pay_TEST_ui47", "invoice_url": None, "status": "agendado",
                                "scheduled_at": datetime.now(timezone.utc) + timedelta(days=5), "google_event_id": "TEST_ev", "meet_url": "https://meet.google.com/tst-abcd-efg",
                                "created_at": datetime.now(timezone.utc)})
    out["laudo"] = {"email": e2, "uid": u2, "order": oid}
    STATE.write_text(json.dumps(out))
    print(json.dumps(out))
else:
    st = json.loads(STATE.read_text())
    DB.laudo_orders.delete_one({"order_id": st["laudo"]["order"]})
    for k in ("nocase", "laudo"):
        DB.users.delete_one({"user_id": st[k]["uid"]})
        DB.notifications.delete_many({"user_id": st[k]["uid"]})
    print("cleaned")
