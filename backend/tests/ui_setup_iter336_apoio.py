# Iter336: escritório TEST_ com dono + apoio convidado (convite aceito) + outro escritório; modos: setup | clean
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
ST = "/tmp/iter336.json"


def mk_user(tag):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i336{tag}{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i336 {tag}", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, f"{uid.lower()}@exemplo.com", tok


if sys.argv[1] == "setup":
    out = {}
    o_uid, o_em, o_tok = mk_user("dono")
    H = {"Authorization": f"Bearer {o_tok}"}
    oid = requests.post(f"{API}/offices", headers=H, json={"name": "TEST_i336 Escritorio", "kind": "escritorio"}, timeout=30).json()["office_id"]
    a_uid, a_em, a_tok = mk_user("apoio")
    inv = requests.post(f"{API}/office/invites", headers=H, json={"email": a_em, "role": "apoio"}, timeout=30)
    print("invite", inv.status_code, inv.text[:120])
    acc = requests.post(f"{API}/convites/{inv.json()['invite_token']}/aceitar", headers={"Authorization": f"Bearer {a_tok}"}, timeout=30)
    print("accept", acc.status_code, acc.text[:120])
    # outro escritório (para 404)
    x_uid, x_em, x_tok = mk_user("outro")
    HX = {"Authorization": f"Bearer {x_tok}"}
    xoid = requests.post(f"{API}/offices", headers=HX, json={"name": "TEST_i336 Outro", "kind": "escritorio"}, timeout=30).json()["office_id"]
    xcli = requests.post(f"{API}/office/clients", headers=HX, json={"name": "TEST_Cliente Outro"}, timeout=30).json()["client_id"]
    out = {"owner": {"user_id": o_uid, "token": o_tok, "office_id": oid}, "apoio": {"user_id": a_uid, "email": a_em, "token": a_tok},
           "outro": {"user_id": x_uid, "token": x_tok, "office_id": xoid, "client_id": xcli}}
    json.dump(out, open(ST, "w"))
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "token"} for k, v in out.items()}))
else:
    d = json.load(open(ST))
    for k in ("owner", "outro"):
        oid = d[k]["office_id"]
        cases = [c["case_id"] for c in db.office_cases.find({"office_id": oid}, {"case_id": 1})]
        db.audit_log.delete_many({"action": "carta_enviada", "caso_id": {"$in": cases}})
        db.motor_resultados.delete_many({"office_id": oid, "rid": {"$regex": "^TEST_"}})
        for c in ("office_client_docs", "office_cases", "office_clients", "office_members", "case_events", "assento_presenca", "acesso_espaco_log", "casos_trilhas", "subscriptions"):
            db[c].delete_many({"office_id": oid})
        for c in ("casos_periodos", "casos_salarios", "casos_trilhas", "casos_planejamento"):
            db[c].delete_many({"chave": f"o:{oid}"})
        db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_i336"}})
    for k in ("owner", "apoio", "outro"):
        db.user_sessions.delete_many({"user_id": d[k]["user_id"]})
        db.acesso_sessoes.delete_many({"user_id": d[k]["user_id"]})
        db.users.delete_one({"user_id": d[k]["user_id"], "name": {"$regex": "^TEST_i336"}})
    print("ok")
