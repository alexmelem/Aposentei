# Seed a TEST_ client with case 'deferido' (eligible for testimonial) for iteration 33 UI tests. Usage: python seed_ui_users_iter33.py [create|cleanup UID]
import os, sys, uuid, json, requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
API = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL")).rstrip("/") + "/api"
M = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

if sys.argv[1] == "create":
    email = f"test_depui_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{API}/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_UI Depoente Silva"}).json()
    uid = d["user"]["user_id"]
    M.users.update_one({"user_id": uid}, {"$set": {"cidade": "Belém", "uf": "PA"}})
    adm = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}).json()["session_token"]
    r = requests.post(f"{API}/admin/clients/{uid}/case-update", headers={"Authorization": f"Bearer {adm}"}, json={"status": "deferido", "text": ""})
    print(json.dumps({"email": email, "uid": uid, "case": r.status_code}))
else:
    uid = sys.argv[2]
    for c in ("testimonials", "cases", "notifications", "user_sessions", "referrals"):
        M[c].delete_many({"user_id": uid})
    M.users.delete_one({"user_id": uid})
    print("cleaned", uid)
