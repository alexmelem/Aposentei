# Iter243: prepara/limpa usuário TEST com espaço escritório (CRM inativo, 5 créditos) e webhook do WhatsApp para o teste de UI
import json
import os
import sys
import time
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
ST = "/tmp/ui_iter243.json"

if sys.argv[1] == "setup":
    uid = f"user_TEST_wa{uuid.uuid4().hex[:6]}"
    now = datetime.now(timezone.utc)
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_UI WhatsApp", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    oid = requests.post(f"{API}/offices", headers={"Authorization": f"Bearer {tok}"}, json={"name": "TEST_UI WA", "kind": "escritorio"}, timeout=30).json()["office_id"]
    gid = f"gr_TEST_{uuid.uuid4().hex[:10]}"
    db.credit_grants.insert_one({"grant_id": gid, "office_id": oid, "tipo": "pacote", "prioridade": 2, "concedido": 5, "bonus": 0, "quantidade": 5,
                                 "valor_pago": 0.0, "origem": "TEST_iter243_ui", "ativo": True, "expira_em": None, "paid_at": now, "at": now})
    seg = f"TESTseg{uuid.uuid4().hex[:8]}"
    db.offices.update_one({"office_id": oid}, {"$set": {"wa": {"segredo": seg, "instance_id": "x"}}})
    for i, (ph, nm, tx) in enumerate((("5511988887777", "TEST Carlos Pereira", "Boa tarde, fui demitido e quero saber do meu FGTS e da aposentadoria"),
                                      ("5511988887777", None, "Trabalhei 25 anos como metalúrgico"),
                                      ("5521977776666", "TEST Beatriz Ramos", "Olá, preciso de ajuda com auxílio-doença"))):
        b = {"type": "ReceivedCallback", "phone": ph, "messageId": f"TESTui{i}{uuid.uuid4().hex[:6]}", "fromMe": False, "momment": int(time.time() * 1000) + i, "text": {"message": tx}}
        if nm:
            b["senderName"] = nm
        requests.post(f"{API}/whatsapp/entrada/{oid}/{seg}", json=b, timeout=30)
    out = {"uid": uid, "tok": tok, "oid": oid, "gid": gid, "seg": seg}
    json.dump(out, open(ST, "w"))
    print(json.dumps(out))
else:
    s = json.load(open(ST))
    oid = s["oid"]
    cl = [c["client_id"] for c in db.office_clients.find({"office_id": oid}, {"client_id": 1})]
    db.office_clients.delete_many({"office_id": oid})
    db.office_crm_contatos.delete_many({"office_id": oid})
    db.office_cases.delete_many({"client_id": {"$in": cl}})
    db.office_crm_tarefas.delete_many({"office_id": oid})
    db.office_crm_cobrancas.delete_many({"office_id": oid})
    db.office_wa_msgs.delete_many({"office_id": oid})
    db.office_wa_conversas.delete_many({"office_id": oid})
    db.credit_grants.delete_one({"grant_id": s["gid"]})
    db.office_members.delete_many({"office_id": oid})
    db.offices.delete_one({"office_id": oid})
    db.users.delete_one({"user_id": s["uid"]})
    print("limpo")
