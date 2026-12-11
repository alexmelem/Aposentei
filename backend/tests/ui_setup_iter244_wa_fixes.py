# Iter244: usuário TEST com espaço (CRM ativo), 2 conversas (uma vinculada a cadastro); modos: setup | setbad (credenciais gravadas que falham) | clean
import base64
import json
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import requests
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = "/tmp/ui_iter244.json"

if sys.argv[1] == "setup":
    uid = f"user_TEST_w4{uuid.uuid4().hex[:6]}"
    now = datetime.now(timezone.utc)
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_UI WA244", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    h = {"Authorization": f"Bearer {tok}"}
    oid = requests.post(f"{API}/offices", headers=h, json={"name": "TEST_UI WA244", "kind": "escritorio"}, timeout=30).json()["office_id"]
    gid = f"gr_TEST_{uuid.uuid4().hex[:10]}"
    db.credit_grants.insert_one({"grant_id": gid, "office_id": oid, "tipo": "pacote", "prioridade": 2, "concedido": 5, "bonus": 0, "quantidade": 5,
                                 "valor_pago": 0.0, "origem": "TEST_iter244_ui", "ativo": True, "expira_em": None, "paid_at": now, "at": now})
    print(requests.post(f"{API}/office/crm/ativar", headers=h, timeout=30).text)
    seg = f"TESTseg{uuid.uuid4().hex[:8]}"
    db.offices.update_one({"office_id": oid}, {"$set": {"wa": {"segredo": seg, "instance_id": "x"}}})
    for i, (ph, nm, tx) in enumerate((("5511988880001", "TEST Carlos Pereira", "Boa tarde, quero saber da minha aposentadoria"),
                                      ("5521977770002", "TEST Beatriz Ramos", "Olá, preciso de ajuda com auxílio-doença"))):
        b = {"type": "ReceivedCallback", "phone": ph, "messageId": f"TESTu4{i}{uuid.uuid4().hex[:6]}", "fromMe": False, "momment": int(time.time() * 1000) + i,
             "text": {"message": tx}, "senderName": nm}
        requests.post(f"{API}/whatsapp/entrada/{oid}/{seg}", json=b, timeout=30)
    print(requests.post(f"{API}/office/whatsapp/conversas/5521977770002/cadastrar", headers=h, json={"name": "TEST Bia Ramos Silva"}, timeout=30).text)
    db.offices.update_one({"office_id": oid}, {"$set": {"wa": None}})  # sem conexão (conversas ficam)
    out = {"uid": uid, "tok": tok, "oid": oid, "gid": gid, "seg": seg}
    json.dump(out, open(ST, "w"))
    print(json.dumps(out))
elif sys.argv[1] == "setbad":
    s = json.load(open(ST))
    key = base64.b64decode(os.environ["PROTOCOL_VAULT_KEY"])
    n = os.urandom(12)
    db.offices.update_one({"office_id": s["oid"]}, {"$set": {"wa": {"instance_id": "TESTINSTBAD", "nonce": n, "ct": AESGCM(key).encrypt(n, b"TESTBADTOKEN", s["oid"].encode()),
                                                                  "segredo": s["seg"]}}})
    print("bad creds gravadas")
elif sys.argv[1] == "state":
    s = json.load(open(ST))
    print((db.offices.find_one({"office_id": s["oid"]}, {"_id": 0, "wa": 1}) or {}).get("wa"))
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
