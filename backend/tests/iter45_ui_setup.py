# Iteration 45 UI helper: create TEST_ client with CPF (setup) / create paid order (pay) / cleanup by saved ids
import json, sys, uuid, random
from pathlib import Path
import requests
from pymongo import MongoClient

ENV = dict(l.split("=", 1) for l in Path("/app/backend/.env").read_text().splitlines() if "=" in l)
DB = MongoClient(ENV["MONGO_URL"].strip('"'))[ENV["DB_NAME"].strip('"')]
BASE = [l.split("=", 1)[1].strip().strip('"') for l in Path("/app/frontend/.env").read_text().splitlines() if l.startswith("EXPO_PUBLIC_BACKEND_URL=")][0].rstrip("/")
STATE = Path("/tmp/iter45_state.json")


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


cmd = sys.argv[1]
st = json.loads(STATE.read_text()) if STATE.exists() else {"users": [], "orders": []}
if cmd == "setup":
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_UI Laudo"}, timeout=30).json()
    uid = r["user"]["user_id"]
    DB.users.update_one({"user_id": uid}, {"$set": {"cpf": cpf(), "phone": "11999998888"}})
    st["users"].append(uid); st["email"] = email; st["token"] = r["session_token"]
    print(email)
elif cmd == "pay":
    dr = DB.doctors.find_one({"email": "medico@aposentei.com"})
    r = requests.post(f"{BASE}/api/laudo/orders", headers={"Authorization": f"Bearer {st['token']}"}, json={"doctor_id": dr["doctor_id"]}, timeout=90)
    print(r.status_code, r.text[:200])
    if r.status_code == 200:
        st["orders"].append(r.json()["order_id"])
    for oid in st["orders"]:
        DB.laudo_orders.update_one({"order_id": oid, "status": "aguardando_pagamento"}, {"$set": {"status": "pago"}})
elif cmd == "show":
    for oid in st["orders"]:
        print(DB.laudo_orders.find_one({"order_id": oid}, {"_id": 0, "order_id": 1, "status": 1, "scheduled_at": 1}))
elif cmd == "cleanup":
    for oid in st["orders"]:
        DB.laudo_orders.delete_one({"order_id": oid})
    for uid in st["users"]:
        for c in ("triages", "user_sessions", "notifications", "laudo_orders", "adhesions", "cases"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    STATE.unlink(missing_ok=True)
    print("cleaned")
STATE.write_text(json.dumps(st))
