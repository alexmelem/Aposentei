# Iteration 7 helper: create/cleanup a TEST_ client with WhatsApp + overdue boleto (to test finance-alert-wa button)
import sys, uuid, requests
from pathlib import Path
from pymongo import MongoClient
from dotenv import dotenv_values

env = dotenv_values("/app/backend/.env")
m = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
BASE = [l.split("=", 1)[1].strip() for l in Path("/app/frontend/.env").read_text().splitlines() if l.startswith("EXPO_PUBLIC_BACKEND_URL=")][0].rstrip("/")

if sys.argv[1] == "create":
    email = f"test_wa7_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_WA Overdue"}).json()
    uid = d["user"]["user_id"]
    r = requests.put(f"{BASE}/api/profile", headers={"Authorization": f"Bearer {d['session_token']}"}, json={"whatsapp": "11987654321"})
    print("profile", r.status_code)
    m.billings.insert_one({"user_id": uid, "mode": "demo", "percentage": 30, "payments": [
        {"asaas_payment_id": f"demo_test7_{uuid.uuid4().hex[:6]}", "kind": "mensalidade", "value": 100.0, "due_date": "2026-09-01", "status": "PENDING", "description": "TEST_ overdue"}]})
    print(uid)
else:
    uid = sys.argv[2]
    for col in ("users", "user_sessions", "billings", "notifications", "documents", "quizzes"):
        m[col].delete_many({"user_id": uid})
    print("cleaned", uid)
