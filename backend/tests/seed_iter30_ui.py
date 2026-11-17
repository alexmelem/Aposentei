# Iteration 30 UI seed: TEST_ users (no plan / with plan+billing / deletion requested no email). "cleanup" arg deletes them via admin API.
import json, os, sys, uuid
from datetime import datetime, timezone, timedelta
import requests
from pymongo import MongoClient

BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
DB = MongoClient("mongodb://localhost:27017")["test_database"]
STATE = "/tmp/iter30_ui.json"

if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    st = json.load(open(STATE))
    tok = requests.post(f"{BASE}/api/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}).json()["session_token"]
    for u in st.values():
        print(u["user_id"], requests.delete(f"{BASE}/api/admin/clients/{u['user_id']}", headers={"Authorization": f"Bearer {tok}"}).status_code)
    sys.exit()

out = {}
for k in ("noplan", "plan", "del"):
    email = f"test_iter30ui_{k}_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "Senha123!", "name": f"TEST_UI30 {k}"}).json()
    out[k] = {"email": email, "password": "Senha123!", "user_id": d["user"]["user_id"]}
json.dump(out, open(STATE, "w"))
uid = out["plan"]["user_id"]
DB.adhesions.insert_one({"adhesion_id": f"adh_t30ui_{uuid.uuid4().hex[:6]}", "user_id": uid, "with_lawyer": False, "plan": "guiado", "price": 1200.0, "installments": 12,
                         "installment_value": 100.0, "accepted": True, "accepted_at": datetime.now(timezone.utc)})
DB.billings.insert_one({"user_id": uid, "status": "ativo", "payments": [{"asaas_payment_id": "t30ui_a", "value": 123.45, "status": "RECEIVED"}, {"asaas_payment_id": "t30ui_b", "value": 77.0, "status": "OVERDUE"}]})
DB.cases.insert_one({"user_id": uid, "status": "exigencia", "case_id": f"case_t30ui_{uuid.uuid4().hex[:6]}"})
DB.users.update_one({"user_id": out["del"]["user_id"]}, {"$set": {"deletion_requested_at": datetime.now(timezone.utc) - timedelta(days=1), "email": ""}})
json.dump(out, open(STATE, "w"))
print(json.dumps(out))
