# Iteration 22 seed/cleanup: TEST_ user with a single NOT-eligible triage (recommended_benefit None, ai_result elegivel False)
import os, sys, uuid, json, requests
from datetime import datetime, timezone
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
STATE = "/tmp/iter22_user.json"
db = MongoClient(os.environ.get("MONGO_URL"))[os.environ.get("DB_NAME")]

if sys.argv[1] == "seed":
    email = f"test_iter22_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Teste123!", "name": "TEST_Iter22"}).json()
    uid = d["user"]["user_id"]
    tid = f"TEST_tri_{uuid.uuid4().hex[:8]}"
    db.triages.insert_one({"triage_id": tid, "user_id": uid, "answers": {}, "recommended_benefit": None,
                           "ai_explanation": "Ainda não cumpre os requisitos de idade.",
                           "ai_result": {"benefit_name": "Aposentadoria por Idade", "elegivel": False, "explicacao": "Ainda não cumpre"},
                           "qa": [{"q": "Qual a sua idade?", "a": "52"}, {"q": "Quantos anos contribuiu?", "a": "10"}],
                           "created_at": datetime.now(timezone.utc)})
    json.dump({"email": email, "password": "Teste123!", "user_id": uid, "token": d["session_token"], "tid": tid}, open(STATE, "w"))
    print("seeded", email)
else:
    s = json.load(open(STATE))
    db.triages.delete_many({"triage_id": s["tid"]})
    at = requests.post(f"{API}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"}).json()["session_token"]
    print("cleanup", s["email"], requests.delete(f"{API}/admin/clients/{s['user_id']}", headers={"Authorization": f"Bearer {at}"}).status_code)
    print("remaining user:", db.users.count_documents({"user_id": s["user_id"]}), "triages:", db.triages.count_documents({"user_id": s["user_id"]}))
