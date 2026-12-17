# Iter351 UI regressão: escritório (advocacia) TEST_ + caso + consumo peca-judicial-recurso; modos: setup | clean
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
ST = "/tmp/iter351_esc.json"

if sys.argv[1] == "setup":
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i351esc{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_i351 Esc", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    h = {"Authorization": f"Bearer {tok}"}
    r = requests.post(f"{API}/offices", headers=h, json={"name": "TEST_i351 Escritorio UI", "kind": "escritorio"}, timeout=30)
    print(r.status_code, r.text[:200])
    oid = r.json()["office_id"]
    cid = requests.post(f"{API}/office/cases", headers=h, json={"title": "TEST_i351 Caso Esc"}, timeout=30).json()["case_id"]
    for slug in ("peca-judicial-recurso",):
        db.consumos.insert_one({"office_id": oid, "servico": slug, "status": "debitado", "at": now, "key": f"TEST_i351{slug}", "creditos": 0})
    json.dump({"uid": uid, "token": tok, "office_id": oid, "case_id": cid}, open(ST, "w"))
    print(json.dumps({"uid": uid, "office_id": oid, "case_id": cid, "token": tok}))
else:
    d = json.load(open(ST))
    oid = d["office_id"]
    for col in ("office_cases", "office_members", "case_events", "assento_presenca", "acesso_espaco_log", "consumos", "peca_jobs", "pecas",
                "subscriptions", "peca_questionarios", "relatorios_simplificados"):
        db[col].delete_many({"office_id": oid})
    db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_i351"}})
    db.user_sessions.delete_many({"user_id": d["uid"]})
    db.users.delete_one({"user_id": d["uid"], "name": {"$regex": "^TEST_i351"}})
    print("ok")
