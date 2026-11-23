# UI test data setup/cleanup for iteration 44 (TEST_ users only). Usage: python ui_setup_iter44.py setup|cleanup
import sys, uuid, json
from datetime import datetime, timezone
from pathlib import Path
import requests
from pymongo import MongoClient

ENV = dict(l.split("=", 1) for l in Path("/app/backend/.env").read_text().splitlines() if "=" in l)
DB = MongoClient(ENV["MONGO_URL"].strip('"'))[ENV["DB_NAME"].strip('"')]
BASE = [l.split("=", 1)[1] for l in Path("/app/frontend/.env").read_text().splitlines() if l.startswith("EXPO_PUBLIC_BACKEND_URL=")][0].strip('"').rstrip("/")
STATE = Path("/tmp/ui44.json")


def signup(tag):
    email = f"test_ui44_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": f"TEST_{tag} Souza"}, timeout=30).json()
    return email, d["session_token"], d["user"]["user_id"]


if sys.argv[1] == "setup":
    out = {}
    # client with plan + medical benefit + paid laudo order (for slot rendering)
    email, tok, uid = signup("UiLaudo")
    DB.triages.insert_one({"triage_id": "tr_ui44", "user_id": uid, "recommended_benefit": "auxilio_doenca", "answers": {"trabalhou_com_carteira": True}, "created_at": datetime.now(timezone.utc)})
    requests.post(f"{BASE}/api/adhesion", headers={"Authorization": f"Bearer {tok}"}, json={"with_lawyer": False, "accepted": True, "authorize_discount": True}, timeout=60)
    requests.post(f"{BASE}/api/me/private-ack", headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    dr = DB.doctors.find_one({"email": "medico@aposentei.com"})
    oid = f"ld_ui44{uuid.uuid4().hex[:4]}"
    DB.laudo_orders.insert_one({"order_id": oid, "user_id": uid, "client_name": "TEST_UiLaudo Souza", "doctor_id": dr["doctor_id"], "doctor_name": dr["name"], "price": 150.0,
                                "doctor_fee": 100.0, "asaas_payment_id": "pay_TEST_ui44", "invoice_url": None, "status": "pago", "scheduled_at": None, "created_at": datetime.now(timezone.utc)})
    # uploaded docs in different categories
    for k in ("rg", "cnis"):
        requests.post(f"{BASE}/api/upload", headers={"Authorization": f"Bearer {tok}"}, files={"file": (f"{k}.pdf", b"%PDF-1.4 x", "application/pdf")}, data={"kind": k}, timeout=60)
    out["client"] = {"email": email, "uid": uid, "order": oid}
    # fresh client (no ack) for private-ack modal
    e2, t2, u2 = signup("UiAck")
    out["fresh"] = {"email": e2, "uid": u2}
    STATE.write_text(json.dumps(out))
    print(json.dumps(out))
else:
    s = json.loads(STATE.read_text())
    for who in s.values():
        uid = who["uid"]
        for c in ("triages", "adhesions", "user_sessions", "documents", "notifications", "billings", "laudo_orders", "appointments", "signatures"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    DB.doctors.update_many({"email": "medico@aposentei.com"}, {"$set": {"active": True}})
    print("cleaned")
