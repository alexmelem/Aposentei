# Iter371 UI: cliente + 2 casos no escritório TEST_ do iter336 e um dono de espaço contábil TEST_ (setup | clean). Ids em /tmp/iter371.json
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
S = json.load(open("/tmp/iter336.json"))
OID = S["owner"]["office_id"]
H = {"Authorization": f"Bearer {S['owner']['token']}", "X-Office-Id": OID}
F = "/tmp/iter371.json"

if sys.argv[1] == "setup":
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_i371 Ana UI"}, timeout=30).json()["client_id"]
    c1 = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i371 Caso Um"}, timeout=30).json()["case_id"]
    c2 = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i371 Caso Dois"}, timeout=30).json()["case_id"]
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i371cont{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_i371 contabil", "role": "patient", "created_at": now, "perfil_inicial": "contabil",
                         "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now, "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    coid = requests.post(f"{API}/offices", headers={"Authorization": f"Bearer {tok}"}, json={"name": "TEST_i371 Contabil", "kind": "contabil"}, timeout=30).json()["office_id"]
    json.dump({"cli": cli, "c1": c1, "c2": c2, "cont_uid": uid, "cont_tok": tok, "cont_oid": coid}, open(F, "w"))
    print({"cli": cli, "c1": c1, "c2": c2, "cont_oid": coid})
else:
    s = json.load(open(F))
    db.office_cases.delete_many({"case_id": {"$in": [s["c1"], s["c2"]]}, "office_id": OID})
    db.case_events.delete_many({"case_id": {"$in": [s["c1"], s["c2"]]}, "office_id": OID})
    db.office_clients.delete_one({"client_id": s["cli"], "office_id": OID})
    for c in ("office_members", "subscriptions", "assento_presenca", "acesso_espaco_log", "office_clients", "office_cases"):
        db[c].delete_many({"office_id": s["cont_oid"]})
    db.offices.delete_one({"office_id": s["cont_oid"], "name": "TEST_i371 Contabil"})
    for c in ("user_sessions", "acesso_sessoes"):
        db[c].delete_many({"user_id": s["cont_uid"]})
    db.users.delete_one({"user_id": s["cont_uid"]})
    print("clean ok")
