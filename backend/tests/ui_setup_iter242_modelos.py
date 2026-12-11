# Iter242: prepara/limpa usuário TEST com espaços contábil e empresa para o teste de UI do CRM por perfil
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
ST = "/tmp/ui_iter242.json"

if sys.argv[1] == "setup":
    uid = f"user_TEST_ui{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_UI Modelo", "role": "patient", "ai_credits": 2, "created_at": datetime.now(timezone.utc),
                         "perfil_inicial": "contabil", "terms_ack_at": datetime.now(timezone.utc), "terms_ack_version": "2026-11-v7", "ia_consent_at": datetime.now(timezone.utc),
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": datetime.now(timezone.utc)})
    now = datetime.now(timezone.utc)
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    h = {"Authorization": f"Bearer {tok}"}
    out = {"uid": uid, "tok": tok, "clients": []}
    for kind in ("contabil", "empresa"):
        oid = requests.post(f"{API}/offices", headers=h, json={"name": f"TEST_UI {kind}", "kind": kind}, timeout=30).json()["office_id"]
        out[kind] = oid
        db.offices.update_one({"office_id": oid}, {"$set": {"crm_ativo_ate": datetime.now(timezone.utc) + timedelta(days=1), "crm_renovar": False}})  # iter243: CRM pago
        requests.post(f"{API}/espacos/ativo", headers=h, json={"office_id": oid}, timeout=30)
        for nm, et in ((f"TEST_{kind} Contrato", "contrato"), (f"TEST_{kind} Doc", "documentacao"), (f"TEST_{kind} Fim", "concluido")):
            out["clients"].append(requests.post(f"{API}/office/crm/clientes", headers=h, json={"name": nm, "etapa": et, "whatsapp": "11999990000", "honorarios": 300}, timeout=30).json()["client_id"])
    requests.post(f"{API}/espacos/ativo", headers=h, json={"office_id": out["contabil"]}, timeout=30)
    json.dump(out, open(ST, "w"))
    print(json.dumps(out))
elif sys.argv[1] == "ativar":
    s = json.load(open(ST))
    print(requests.post(f"{API}/espacos/ativo", headers={"Authorization": f"Bearer {s['tok']}"}, json={"office_id": s[sys.argv[2]]}, timeout=30).json())
else:
    s = json.load(open(ST))
    oids = [s["contabil"], s["empresa"]]
    cl = s["clients"] + [c["client_id"] for c in db.office_clients.find({"office_id": {"$in": oids}}, {"client_id": 1})]
    db.office_clients.delete_many({"client_id": {"$in": cl}})
    db.office_crm_contatos.delete_many({"client_id": {"$in": cl}})
    db.office_cases.delete_many({"client_id": {"$in": cl}})
    db.office_crm_tarefas.delete_many({"office_id": {"$in": oids}})
    db.office_members.delete_many({"office_id": {"$in": oids}})
    db.offices.delete_many({"office_id": {"$in": oids}})
    db.users.delete_one({"user_id": s["uid"]})
    print("limpo")
