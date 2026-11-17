# Iteration 23 seed/cleanup: TEST_ user with aposentadoria_tempo triage + paid cnis_support row (no real Asaas call)
import os, sys, uuid, json, requests
from datetime import datetime, timezone
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
STATE = "/tmp/iter23_user.json"
db = MongoClient(os.environ.get("MONGO_URL"))[os.environ.get("DB_NAME")]

if sys.argv[1] == "seed":
    email = f"test_iter23_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Teste123!", "name": "TEST_Iter23"}).json()
    uid = d["user"]["user_id"]
    tid = f"TEST_tri_{uuid.uuid4().hex[:8]}"
    pay = f"pay_TEST_{uuid.uuid4().hex[:8]}"
    db.triages.insert_one({"triage_id": tid, "user_id": uid, "answers": {"sexo": "M"}, "recommended_benefit": "aposentadoria_tempo",
                           "ai_explanation": "Você trabalhou muitos anos com carteira assinada.",
                           "ai_result": {"benefit_key": "aposentadoria_tempo", "benefit_name": "Aposentadoria por Tempo de Contribuição", "elegivel": True, "explicacao": "Pode ter direito"},
                           "qa": [{"q": "Trabalhou mais de 35 anos?", "a": "SIM"}], "created_at": datetime.now(timezone.utc)})
    db.cnis_support.insert_one({"user_id": uid, "asaas_payment_id": pay, "value": 100.0, "invoice_url": "https://example.com/TEST", "status": "pago",
                                "created_at": datetime.now(timezone.utc), "paid_at": datetime.now(timezone.utc)})
    json.dump({"email": email, "password": "Teste123!", "user_id": uid, "tid": tid, "pay": pay}, open(STATE, "w"))
    print("seeded", email, uid)
else:
    s = json.load(open(STATE))
    db.triages.delete_many({"triage_id": s["tid"]})
    db.cnis_support.delete_many({"asaas_payment_id": s["pay"]})
    db.documents.delete_many({"user_id": s["user_id"]})
    at = requests.post(f"{API}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"}).json()["session_token"]
    print("cleanup", s["email"], requests.delete(f"{API}/admin/clients/{s['user_id']}", headers={"Authorization": f"Bearer {at}"}).status_code)
    print("remaining user:", db.users.count_documents({"user_id": s["user_id"]}))
