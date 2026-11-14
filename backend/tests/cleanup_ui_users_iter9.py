# Iteration 9: verify UI user's path_choice summary, then delete only the TEST_ users created by seed_ui_users_iter9.py
import json, requests
from pathlib import Path
from pymongo import MongoClient
env = dict(l.split("=", 1) for l in Path("/app/backend/.env").read_text().splitlines() if "=" in l)
BASE = [l.split("=",1)[1].strip() for l in Path("/app/frontend/.env").read_text().splitlines() if l.startswith("EXPO_PUBLIC_BACKEND_URL=")][0].rstrip("/")
users = json.loads(Path("/tmp/ui9_users.json").read_text())
tok = requests.post(f"{BASE}/api/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}).json()["session_token"]
for u in users:
    d = requests.get(f"{BASE}/api/admin/clients/{u['user_id']}", headers={"Authorization": f"Bearer {tok}"}).json()
    print(u["email"], [l for l in d["summary"].splitlines() if "Escolha" in l])
db = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
for u in users:
    for c in db.list_collection_names():
        if c != "users":
            db[c].delete_many({"user_id": u["user_id"]})
    db.users.delete_one({"user_id": u["user_id"]})
print("cleaned", [u["user_id"] for u in users])
