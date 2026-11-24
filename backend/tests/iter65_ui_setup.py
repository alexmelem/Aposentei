# Iteration 65 UI setup/cleanup: TEST_ user with 2-day-old triage so a followup task shows in admin Tarefas.
# usage: python iter65_ui_setup.py create | python iter65_ui_setup.py cleanup <user_id>
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

import requests
from pymongo import MongoClient

API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def admin_h():
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    return {"Authorization": "Bearer " + r.json()["session_token"]}


if sys.argv[1] == "create":
    email = f"TEST_it65ui_{uuid.uuid4().hex[:6]}@exemplo.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "teste123", "name": "TEST Followup UI", "phone": "(91) 98806-5060"}, timeout=30)
    uid = r.json()["user"]["user_id"]
    DB.triages.insert_one({"triage_id": f"tri_TEST_it65ui_{uuid.uuid4().hex[:8]}", "user_id": uid, "answers": {}, "recommended_benefit": "bpc",
                           "created_at": datetime.now(timezone.utc) - timedelta(days=2)})
    print(uid)
else:
    uid = sys.argv[2]
    DB.task_done.delete_many({"task_id": f"followup:{uid}"})
    print("delete", requests.delete(f"{API}/admin/clients/{uid}", headers=admin_h(), timeout=30).status_code)
    DB.triages.delete_many({"user_id": uid})
    print("left users", DB.users.count_documents({"user_id": uid}), "triages", DB.triages.count_documents({"user_id": uid}))
