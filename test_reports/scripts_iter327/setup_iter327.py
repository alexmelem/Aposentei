# Iter327: TEST_ consumidor + escritório (advogado/proprietário) com cliente/caso + membro apoio + contabilidade; modos: setup | clean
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
ST = "/tmp/ui_iter327.json"


def mk_user(tag, perfil):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i327{tag}{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_UI {tag}", "role": "patient", "created_at": now,
                         "perfil_inicial": perfil, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, tok


if sys.argv[1] == "setup":
    out = {}
    uid, tok = mk_user("cons", "consumidor")
    out["cons"] = {"user_id": uid, "token": tok}
    for chave, kind in (("esc", "escritorio"), ("cont", "contabil")):
        uid, tok = mk_user(chave, kind)
        h = {"Authorization": f"Bearer {tok}"}
        oid = requests.post(f"{API}/offices", headers=h, json={"name": f"TEST_UI {chave}", "kind": kind}, timeout=30).json()["office_id"]
        h["X-Office-Id"] = oid
        cli = requests.post(f"{API}/office/clients", headers=h, json={"name": "TEST_Cliente Joao", "contact": "joao@exemplo.com"}, timeout=30).json().get("client_id")
        cs = requests.post(f"{API}/office/cases", headers=h, json={"title": "TEST_Caso Joao", "client_id": cli}, timeout=30).json()["case_id"]
        out[chave] = {"user_id": uid, "token": tok, "office_id": oid, "client_id": cli, "case_id": cs}
    # membro apoio no escritório
    uid, tok = mk_user("apoio", "escritorio")
    db.office_members.insert_one({"office_id": out["esc"]["office_id"], "user_id": uid, "email": f"{uid.lower()}@exemplo.com", "role": "apoio", "status": "ativo",
                                  "created_at": datetime.now(timezone.utc), "member_id": f"TEST_{uuid.uuid4().hex[:8]}"})
    out["apoio"] = {"user_id": uid, "token": tok, "office_id": out["esc"]["office_id"]}
    json.dump(out, open(ST, "w"))
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "token"} for k, v in out.items()}, indent=1))
else:
    d = json.load(open(ST))
    for k in ("esc", "cont"):
        oid = d[k]["office_id"]
        for c in ("office_client_docs", "office_client_cnis", "office_cases", "office_clients", "office_members", "case_events", "assento_presenca", "acesso_espaco_log",
                  "office_crm_fechamentos", "casos_periodos", "casos_salarios", "casos_trilhas"):
            db[c].delete_many({"office_id": oid})
        for c in ("casos_periodos", "casos_salarios", "casos_trilhas"):
            db[c].delete_many({"chave": f"o:{oid}"})
        db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_UI"}})
    for k in d.values():
        uid = k["user_id"]
        for c in ("documents", "casos_periodos", "casos_salarios", "casos_trilhas"):
            print(c, db[c].delete_many({"$or": [{"user_id": uid}, {"chave": f"u:{uid}"}]}).deleted_count)
        db.user_sessions.delete_many({"user_id": uid})
        db.notifications.delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid, "name": {"$regex": "^TEST_UI"}})
    print("ok")
