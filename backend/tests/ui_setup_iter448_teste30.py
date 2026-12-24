# Iter448 UI: dono TEST_ com 3 espaços + link "todos" 30 dias/5 créditos ativado; modos: setup | exhaust | clean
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
ST = "/tmp/iter448.json"

if sys.argv[1] == "setup":
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i448ui{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_i448 UI", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "perfil": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    H = {"Authorization": f"Bearer {tok}"}
    oids = [requests.post(f"{API}/espacos", headers=H, json={"catalogo": k, "nome": f"TEST_i448 UI {k}"}, timeout=30).json()["office_id"] for k in ("empresa", "contabil", "escritorio")]
    a = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30).json()["session_token"]
    lt = requests.post(f"{API}/admin/teste-links", headers={"Authorization": f"Bearer {a}"}, json={"perfil": "todos", "dias": 30, "creditos": 5, "nome": "TEST_i448 UI"}, timeout=30).json()["token"]
    r = requests.post(f"{API}/teste/{lt}/ativar", headers=H, timeout=30)
    print("ativar", r.status_code, r.text[:200])
    requests.post(f"{API}/espacos/ativo", headers=H, json={"office_id": oids[2]}, timeout=30)
    json.dump({"user_id": uid, "token": tok, "offices": oids, "links": [lt]}, open(ST, "w"))
    print(json.dumps({"user_id": uid, "offices": oids, "link": lt}))
elif sys.argv[1] == "exhaust":
    d = json.load(open(ST))
    for oid in d["offices"]:
        db.subscriptions.update_one({"office_id": oid}, {"$set": {"usos_extras": 0}})
        db.consumos.insert_one({"office_id": oid, "key": f"TEST_i448:{uuid.uuid4().hex}", "servico": "TEST", "creditos": 0, "status": "ilimitado", "custo_normal": 1, "at": datetime.now(timezone.utc)})
    print("ok")
elif sys.argv[1] == "expire":
    d = json.load(open(ST))
    for oid in d["offices"]:
        db.subscriptions.update_one({"office_id": oid}, {"$set": {"pago_ate": datetime.now(timezone.utc) - timedelta(hours=1), "status": "expirada", "ilimitado": False}})
    print("ok")
elif sys.argv[1] == "newlink":
    d = json.load(open(ST))
    a = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30).json()["session_token"]
    lt = requests.post(f"{API}/admin/teste-links", headers={"Authorization": f"Bearer {a}"}, json={"perfil": "contabil", "dias": 30, "creditos": 3}, timeout=30).json()["token"]
    d["links"].append(lt)
    json.dump(d, open(ST, "w"))
    print(lt)
elif sys.argv[1] == "addlink":
    d = json.load(open(ST))
    d["links"].append(sys.argv[2])
    json.dump(d, open(ST, "w"))
else:
    d = json.load(open(ST))
    for oid in d["offices"]:
        for c in ("subscriptions", "office_members", "consumos", "acesso_espaco_log", "credit_grants"):
            db[c].delete_many({"office_id": oid})
        db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_i448"}})
    db.user_sessions.delete_many({"user_id": d["user_id"]})
    db.users.delete_one({"user_id": d["user_id"], "name": {"$regex": "^TEST_i448"}})
    db.teste_links.delete_many({"token": {"$in": d["links"]}})
    print("ok")
