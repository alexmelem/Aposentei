# Iter322: espaços TEST_ (escritório com caso, escritório sem caso, contabilidade com caso, empresa sem caso); modos: setup | clean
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
ST = "/tmp/ui_iter322.json"
CONF = [("esc_com", "escritorio", True), ("esc_sem", "escritorio", False), ("cont", "contabil", True), ("emp", "empresa", False)]

if sys.argv[1] == "setup":
    out = {}
    now = datetime.now(timezone.utc)
    for chave, kind, com in CONF:
        uid = f"user_TEST_i322{uuid.uuid4().hex[:6]}"
        db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_UI {chave}", "role": "patient", "created_at": now,
                             "perfil_inicial": kind, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                             "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
        tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
        h = {"Authorization": f"Bearer {tok}"}
        r = requests.post(f"{API}/offices", headers=h, json={"name": f"TEST_UI {chave}", "kind": kind}, timeout=30)
        oid = r.json()["office_id"]
        h["X-Office-Id"] = oid
        o = {"user_id": uid, "token": tok, "office_id": oid, "kind": kind}
        if com:
            rc = requests.post(f"{API}/office/clients", headers=h, json={"name": "TEST_Cliente Joao", "contact": "joao@exemplo.com"}, timeout=30)
            cli = rc.json().get("client_id")
            cs = requests.post(f"{API}/office/cases", headers=h, json={"title": "TEST_Caso Joao", "client_id": cli}, timeout=30).json()["case_id"]
            cs2 = requests.post(f"{API}/office/cases", headers=h, json={"title": "TEST_Caso Segundo", "client_id": cli}, timeout=30).json()["case_id"]
            for k in ("cnis", "rg"):
                db.office_client_docs.insert_one({"doc_id": f"TEST_{uuid.uuid4().hex[:10]}", "office_id": oid, "client_id": cli, "kind": k, "filename": f"TEST_{k}.pdf",
                                                  "deleted_at": None, "created_at": now})
            o.update({"client_id": cli, "case_id": cs, "case_id2": cs2})
        out[chave] = o
        print(chave, r.status_code, o.get("case_id"))
    json.dump(out, open(ST, "w"))
else:
    d = json.load(open(ST))
    for o in d.values():
        oid, uid = o["office_id"], o["user_id"]
        for c in ("office_client_docs", "office_cases", "office_clients", "office_members", "case_events", "assento_presenca", "acesso_espaco_log", "office_crm_fechamentos", "casos_periodos", "casos_salarios", "casos_trilhas"):
            print(c, db[c].delete_many({"office_id": oid}).deleted_count)
        for c in ("casos_periodos", "casos_salarios", "casos_trilhas"):
            db[c].delete_many({"chave": f"o:{oid}"})
        db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_UI"}})
        db.user_sessions.delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid, "name": {"$regex": "^TEST_UI"}})
    print("ok")
