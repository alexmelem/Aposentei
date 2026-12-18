# Iter387 UI setup: Modelos de mensagem do WhatsApp (CRM). Dono TEST_ + escritório com teste do CRM, 1 cliente (número fictício) e 1 conversa plantada. Uso: setup | clean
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
ST = "/tmp/iter387.json"
FONE = "5511900007387"  # número fictício: o escritório de teste não tem WhatsApp conectado

if sys.argv[1] == "setup":
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i387{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_i387 Dono", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    h = {"Authorization": f"Bearer {tok}"}
    oid = requests.post(f"{API}/offices", headers=h, json={"name": "TEST_i387 Advocacia", "kind": "escritorio"}, timeout=30).json()["office_id"]
    db.offices.update_one({"office_id": oid}, {"$set": {"crm_teste_ate": now + timedelta(days=5)}})
    h["X-Office-Id"] = oid
    r = requests.post(f"{API}/office/crm/clientes", headers=h, json={"name": "TEST_Joana Silva", "whatsapp": FONE, "etapa": "triagem"}, timeout=30)
    print("cliente", r.status_code, r.text[:200])
    db.office_wa_conversas.insert_one({"office_id": oid, "phone": FONE, "nome": "Joana Pereira", "ultima": "Oi, preciso de ajuda", "ultima_em": now,
                                       "criada_em": now, "nao_lidas": 1, "client_id": None})
    db.office_wa_msgs.insert_one({"office_id": oid, "phone": FONE, "msg_id": f"TEST_{uuid.uuid4().hex[:8]}", "de_mim": False, "texto": "Oi, preciso de ajuda", "em": now})
    json.dump({"user_id": uid, "token": tok, "office_id": oid, "phone": FONE}, open(ST, "w"))
    print(json.dumps({"user_id": uid, "office_id": oid}))
else:
    d = json.load(open(ST))
    oid = d["office_id"]
    for c in ("office_cases", "office_clients", "office_members", "office_wa_conversas", "office_wa_msgs", "office_crm_contatos", "office_prefs", "subscriptions"):
        db[c].delete_many({"office_id": oid})
    db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_i387"}})
    db.users.delete_one({"user_id": d["user_id"]})
    db.user_sessions.delete_many({"user_id": d["user_id"]})
    print("clean ok")
