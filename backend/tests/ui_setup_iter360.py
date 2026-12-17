# Iter360 UI: dono TEST_ escritório (2 clientes, 1 caso do cliente B) + dono contábil; tokens em /tmp/iter360.json. modos: setup | clean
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
ST = "/tmp/iter360.json"

if sys.argv[1] == "setup":
    now = datetime.now(timezone.utc)
    out = {}
    for kind in ("escritorio", "contabil"):
        uid = f"user_TEST_i360ui{kind[:3]}{uuid.uuid4().hex[:6]}"
        db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i360ui {kind}", "role": "patient", "created_at": now,
                             "perfil_inicial": kind, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                             "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
        tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
        h = {"Authorization": f"Bearer {tok}"}
        oid = requests.post(f"{API}/offices", headers=h, json={"name": f"TEST_i360ui {kind}", "kind": kind}, timeout=30).json()["office_id"]
        a = requests.post(f"{API}/office/clients", headers=h, json={"name": "TEST_Ana Alfa", "contact": "(11) 98888-0000"}, timeout=30).json()["client_id"]
        b = requests.post(f"{API}/office/clients", headers=h, json={"name": "TEST_Bruno Beta", "contact": "(11) 97777-0000"}, timeout=30).json()["client_id"]
        cr = requests.post(f"{API}/office/cases", headers=h, json={"title": "TEST_Caso Bruno", "client_id": b}, timeout=30)
        out[kind] = {"uid": uid, "token": tok, "office_id": oid, "cli_a": a, "cli_b": b, "case_b": cr.json().get("case_id"), "case_status": cr.status_code}
    json.dump(out, open(ST, "w"))
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "token"} for k, v in out.items()}))
else:
    d = json.load(open(ST))
    for kind, v in d.items():
        oid = v["office_id"]
        for col in ("office_cases", "office_members", "office_clients", "office_agenda", "case_events", "assento_presenca", "acesso_espaco_log", "consumos",
                    "subscriptions", "crm_cards", "casos_trilhas", "pecas", "peca_jobs", "relatorios_simplificados"):
            db[col].delete_many({"office_id": oid})
        db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_i360ui"}})
        db.user_sessions.delete_many({"user_id": v["uid"]})
        db.users.delete_one({"user_id": v["uid"], "name": {"$regex": "^TEST_i360ui"}})
    print("ok")
