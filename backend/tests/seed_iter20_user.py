# Iteration 20 seed/cleanup: TEST_ user with 2 triages (older eligible quiz + newer NOT eligible quiz) inserted in Mongo
import os, sys, uuid, json, requests
from datetime import datetime, timezone, timedelta
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
STATE = "/tmp/iter20_user.json"
db = MongoClient(os.environ.get("MONGO_URL"))[os.environ.get("DB_NAME")]


def h(t):
    return {"Authorization": f"Bearer {t}"}


if sys.argv[1] == "seed":
    email = f"test_iter20_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Teste123!", "name": "TEST_Iter20"}).json()
    uid = d["user"]["user_id"]
    now = datetime.now(timezone.utc)
    old_id, new_id = f"TEST_tri_{uuid.uuid4().hex[:8]}", f"TEST_tri_{uuid.uuid4().hex[:8]}"
    db.triages.insert_many([
        {"triage_id": old_id, "user_id": uid, "answers": {}, "recommended_benefit": "auxilio_doenca",
         "ai_explanation": "TEST_OLD explicacao: voce tem laudo e esta afastado.",
         "ai_result": {"benefit_name": "Auxílio-Doença", "elegivel": True, "explicacao": "Tem laudo"},
         "qa": [{"q": "Tem laudo médico?", "a": "sim"}], "created_at": now - timedelta(days=3)},
        {"triage_id": new_id, "user_id": uid, "answers": {}, "recommended_benefit": None,
         "ai_explanation": "Ainda não cumpre os requisitos de idade.",
         "ai_result": {"benefit_name": "Aposentadoria por Idade", "elegivel": False, "explicacao": "Ainda não cumpre"},
         "qa": [{"q": "Qual a sua idade?", "a": "52"}, {"q": "Quantos anos contribuiu?", "a": "10"}], "created_at": now},
    ])
    json.dump({"email": email, "user_id": uid, "token": d["session_token"], "old": old_id, "new": new_id}, open(STATE, "w"))
    print("seeded", email)
else:
    s = json.load(open(STATE))
    db.triages.delete_many({"triage_id": {"$in": [s["old"], s["new"]]}})
    at = requests.post(f"{API}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"}).json()["session_token"]
    print("cleanup", s["email"], requests.delete(f"{API}/admin/clients/{s['user_id']}", headers=h(at)).status_code)
