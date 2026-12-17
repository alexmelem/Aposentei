# Iter358 UI: contas TEST_ contabil/empresa/escritorio SEM espaço (auto-criação em /escritorio); tokens em /tmp/iter358.json. modos: setup | clean
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = "/tmp/iter358.json"

if sys.argv[1] == "setup":
    now = datetime.now(timezone.utc)
    out = {}
    for kind in ("contabil", "empresa", "escritorio"):
        uid = f"user_TEST_i358{kind[:3]}{uuid.uuid4().hex[:6]}"
        db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i358 Nome {kind}", "role": "patient", "created_at": now,
                             "perfil_inicial": kind, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                             "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
        tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
        out[kind] = {"uid": uid, "token": tok}
    json.dump(out, open(ST, "w"))
    print("ok")
else:
    d = json.load(open(ST))
    for kind, v in d.items():
        for o in list(db.offices.find({"owner_user_id": v["uid"]}, {"office_id": 1})):
            oid = o["office_id"]
            for col in ("office_cases", "office_members", "office_clients", "case_events", "assento_presenca", "acesso_espaco_log", "consumos", "subscriptions", "crm_cards", "integra_contador"):
                db[col].delete_many({"office_id": oid})
            db.casos_trilhas.delete_many({"chave": f"o:{oid}"})
            db.offices.delete_one({"office_id": oid, "owner_user_id": v["uid"]})
        db.user_sessions.delete_many({"user_id": v["uid"]})
        db.users.delete_one({"user_id": v["uid"], "name": {"$regex": "^TEST_i358"}})
    print("ok")
