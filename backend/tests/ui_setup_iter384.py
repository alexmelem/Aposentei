# Iter384 setup: escritórios TEST_ advocacia/contabil/empresa + apoio (contabil) + outro escritório; clientes e casos. Uso: setup | clean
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
ST = "/tmp/iter384.json"


def mk_user(tag, perfil="escritorio"):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i384{tag}{uuid.uuid4().hex[:6]}"
    em = f"{uid.lower()}@exemplo.com"
    db.users.insert_one({"user_id": uid, "email": em, "name": f"TEST_i384 {tag}", "role": "patient", "created_at": now,
                         "perfil_inicial": perfil, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, em, tok


if sys.argv[1] == "setup":
    out = {}
    for kind in ("escritorio", "contabil", "empresa", "outro"):
        uid, em, tok = mk_user(kind, kind if kind != "outro" else "escritorio")
        H = {"Authorization": f"Bearer {tok}"}
        oid = requests.post(f"{API}/offices", headers=H, json={"name": f"TEST_i384 {kind}", "kind": kind if kind != "outro" else "escritorio"}, timeout=30).json()["office_id"]
        cli = requests.post(f"{API}/office/clients", headers=H, json={"name": f"TEST_Cliente {kind}"}, timeout=30).json()["client_id"]
        cases = [requests.post(f"{API}/office/cases", headers=H, json={"title": f"TEST_Caso {i} {kind}", "client_id": cli}, timeout=30).json()["case_id"] for i in (1, 2)]
        out[kind] = {"user_id": uid, "token": tok, "office_id": oid, "client_id": cli, "cases": cases}
    a_uid, a_em, a_tok = mk_user("apoio")
    H = {"Authorization": f"Bearer {out['contabil']['token']}"}
    inv = requests.post(f"{API}/office/invites", headers=H, json={"email": a_em, "role": "apoio"}, timeout=30)
    acc = requests.post(f"{API}/convites/{inv.json()['invite_token']}/aceitar", headers={"Authorization": f"Bearer {a_tok}"}, timeout=30)
    print("apoio", inv.status_code, acc.status_code)
    out["apoio"] = {"user_id": a_uid, "token": a_tok, "office_id": out["contabil"]["office_id"]}
    json.dump(out, open(ST, "w"))
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "token"} for k, v in out.items()}))
else:
    d = json.load(open(ST))
    for k, v in d.items():
        if k == "apoio":
            continue
        oid = v["office_id"]
        for c in ("office_cases", "office_clients", "office_members", "acesso_espaco_log", "subscriptions", "form_rascunhos", "djen_oabs", "case_events",
                  "office_prefs", "office_invites", "motor_resultados", "office_agenda"):
            db[c].delete_many({"office_id": oid})
        db.casos_trilhas.delete_many({"chave": f"o:{oid}"})
        db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_i384"}})
    for k, v in d.items():
        db.users.delete_one({"user_id": v["user_id"], "name": {"$regex": "^TEST_i384"}})
        db.user_sessions.delete_many({"user_id": v["user_id"]})
    print("clean ok")
