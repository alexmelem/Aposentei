# Iteration 26 UI seed: TEST_ users for rescinded adhesion / billing labels / rescission error position. Prints JSON.
import os, sys, json, uuid, subprocess, requests
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
out = {}
for tag in ("resc", "err"):
    email = f"test_iter26ui_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Teste123!", "name": f"TEST_Iter26 {tag}"}).json()
    uid = d["user"]["user_id"]
    DB.adhesions.insert_one({"adhesion_id": f"TEST_adh_{uuid.uuid4().hex[:8]}", "user_id": uid, "with_lawyer": False, "plan": "guiado",
                             "price": 1621.0, "installments": 12, "accepted": True, "accepted_at": datetime.now(timezone.utc) - timedelta(days=10)})
    out[tag] = {"email": email, "uid": uid}
r = subprocess.run([sys.executable, "/app/backend/tests/iter25_inproc.py", "multa", out["resc"]["uid"]], capture_output=True, text=True)
assert "RESULT" in r.stdout, r.stdout + r.stderr
due = (datetime.now().date() + timedelta(days=5)).isoformat()
DB.billings.update_one({"user_id": out["resc"]["uid"]}, {"$push": {"payments": {"asaas_payment_id": f"demo_TEST{uuid.uuid4().hex[:8]}", "value": 1228.0, "status": "PENDING",
                        "due_date": due, "kind": "antecipada", "installment_number": 1, "description": "TEST antecipada", "digitable_line": "1234"}}})
print(json.dumps(out))
