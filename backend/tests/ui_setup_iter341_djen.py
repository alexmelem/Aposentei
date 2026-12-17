# Iter341 UI: escritório TEST_ com dono + advogado convidado; espaço contábil e espaço empresa (donos). modos: setup | clean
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
ST = "/tmp/iter341.json"


def mk_user(tag):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i341ui{tag}{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i341ui {tag}", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, f"{uid.lower()}@exemplo.com", tok


if sys.argv[1] == "setup":
    out = {"users": [], "offices": []}
    for kind in ("escritorio", "contabil", "empresa"):
        uid, em, tok = mk_user(kind)
        out["users"].append(uid)
        oid = requests.post(f"{API}/offices", headers={"Authorization": f"Bearer {tok}"}, json={"name": f"TEST_i341ui {kind}", "kind": kind}, timeout=30).json()["office_id"]
        out["offices"].append(oid)
        out[kind] = {"token": tok, "office_id": oid}
    uid, em, tok = mk_user("advogado")
    out["users"].append(uid)
    inv = requests.post(f"{API}/office/invites", headers={"Authorization": f"Bearer {out['escritorio']['token']}"}, json={"email": em, "role": "advogado"}, timeout=30)
    acc = requests.post(f"{API}/convites/{inv.json()['invite_token']}/aceitar", headers={"Authorization": f"Bearer {tok}"}, timeout=30)
    print("advogado", inv.status_code, acc.status_code)
    out["advogado"] = {"token": tok}
    json.dump(out, open(ST, "w"))
    print("ok", out["offices"])
else:
    d = json.load(open(ST))
    for oid in d["offices"]:
        for c in ("office_members", "office_invites", "subscriptions", "djen_oabs", "djen_coletas", "acesso_espaco_log", "assento_presenca", "office_pages"):
            db[c].delete_many({"office_id": oid})
        db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_i341ui"}})
    for uid in d["users"]:
        db.user_sessions.delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid, "name": {"$regex": "^TEST_i341ui"}})
    print("ok")
