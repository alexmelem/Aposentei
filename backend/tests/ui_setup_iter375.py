# Iter375 UI setup: donos TEST_ com escritório kind contabil e kind empresa (tour por perfil). Uso: setup | clean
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
ST = "/tmp/iter375.json"


def mk_user(tag):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i375{tag}{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i375 {tag}", "role": "patient", "created_at": now,
                         "perfil_inicial": tag, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, tok


if sys.argv[1] == "setup":
    out = {}
    for kind in ("contabil", "empresa"):
        uid, tok = mk_user(kind)
        oid = requests.post(f"{API}/offices", headers={"Authorization": f"Bearer {tok}"}, json={"name": f"TEST_i375 {kind}", "kind": kind}, timeout=30).json()["office_id"]
        out[kind] = {"user_id": uid, "token": tok, "office_id": oid}
    json.dump(out, open(ST, "w"))
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "token"} for k, v in out.items()}))
else:
    d = json.load(open(ST))
    for k, v in d.items():
        oid = v["office_id"]
        for c in ("office_cases", "office_clients", "office_members", "acesso_espaco_log", "subscriptions", "ic_vinculados", "office_empresas", "office_prefs"):
            db[c].delete_many({"office_id": oid})
        db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_i375"}})
        db.users.delete_one({"user_id": v["user_id"]})
        db.user_sessions.delete_many({"user_id": v["user_id"]})
    print("clean ok")
