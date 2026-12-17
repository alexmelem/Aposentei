# Iter357 UI: 3 profissionais TEST_ (escritorio/contabil/empresa) com escritório + 1 cliente cada; tokens em /tmp/iter357.json. modos: setup | clean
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
ST = "/tmp/iter357.json"

if sys.argv[1] == "setup":
    now = datetime.now(timezone.utc)
    out = {}
    for kind in ("escritorio", "contabil", "empresa"):
        uid = f"user_TEST_i357{kind[:3]}{uuid.uuid4().hex[:6]}"
        db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i357 {kind}", "role": "patient", "created_at": now,
                             "perfil_inicial": kind, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                             "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
        tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
        h = {"Authorization": f"Bearer {tok}"}
        oid = requests.post(f"{API}/offices", headers=h, json={"name": f"TEST_i357 {kind}", "kind": kind}, timeout=30).json()["office_id"]
        cl = requests.post(f"{API}/office/clients", headers=h, json={"name": f"TEST_i357 Cliente {kind}", "contact": "(11) 98888-0000"}, timeout=30).json()["client_id"]
        out[kind] = {"uid": uid, "token": tok, "office_id": oid, "client_id": cl}
    json.dump(out, open(ST, "w"))
    print(json.dumps({k: {"office_id": v["office_id"], "client_id": v["client_id"]} for k, v in out.items()}))
else:
    d = json.load(open(ST))
    for kind, v in d.items():
        oid = v["office_id"]
        for col in ("office_cases", "office_members", "office_clients", "case_events", "assento_presenca", "acesso_espaco_log", "consumos", "subscriptions", "crm_cards"):
            db[col].delete_many({"office_id": oid})
        db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_i357"}})
        db.user_sessions.delete_many({"user_id": v["uid"]})
        db.users.delete_one({"user_id": v["uid"], "name": {"$regex": "^TEST_i357"}})
    print("ok")
