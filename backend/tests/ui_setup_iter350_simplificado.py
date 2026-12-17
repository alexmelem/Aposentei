# Iter350 UI: contabil TEST_ sem OAB + caso + consumo de peca-judicial-recurso + job pronto simplificado (evita 2a geração de IA); modos: setup | clean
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
ST = "/tmp/iter350.json"

if sys.argv[1] == "setup":
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i350ui{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_i350 UI", "role": "patient", "created_at": now,
                         "perfil_inicial": "contabil", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    h = {"Authorization": f"Bearer {tok}"}
    oid = requests.post(f"{API}/offices", headers=h, json={"name": "TEST_i350 Contabil UI", "kind": "contabil"}, timeout=30).json()["office_id"]
    cid = requests.post(f"{API}/office/cases", headers=h, json={"title": "TEST_i350 Caso UI"}, timeout=30).json()["case_id"]
    db.consumos.insert_one({"office_id": oid, "servico": "peca-judicial-recurso", "status": "debitado", "at": now, "key": "TEST_i350ui", "creditos": 0})
    jid = f"pj_TEST{uuid.uuid4().hex[:6]}"
    db.peca_jobs.insert_one({"job_id": jid, "user_id": uid, "office_id": oid, "case_id": cid, "estado": "pronto", "criado_em": now, "fim_em": now, "peca_id": None,
                             "simplificado": True, "aviso": "Sem perfil de advogado ou OAB cadastrada, este serviço entrega um relatório simplificado: análise e orientação, sem parecer jurídico e sem peça judicial.",
                             "texto": "TEST_i350 Relatório simplificado.\n\n1) Resumo do caso\nSegurada de 58 anos com auxílio cessado.\n\n4) Próximos passos\nReunir laudos.\n\nPara parecer jurídico ou peça, procure um advogado."})
    json.dump({"uid": uid, "token": tok, "office_id": oid, "case_id": cid, "job_id": jid}, open(ST, "w"))
    print(json.dumps({"uid": uid, "office_id": oid, "case_id": cid, "job_id": jid}))
else:
    d = json.load(open(ST))
    oid = d["office_id"]
    for col in ("office_cases", "office_members", "case_events", "assento_presenca", "acesso_espaco_log", "consumos", "peca_jobs", "pecas", "subscriptions", "peca_questionarios", "relatorios_simplificados"):
        db[col].delete_many({"office_id": oid})
    db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_i350"}})
    db.user_sessions.delete_many({"user_id": d["uid"]})
    db.users.delete_one({"user_id": d["uid"], "name": {"$regex": "^TEST_i350"}})
    print("ok")
