# Iter245: espaço TEST (CRM ativo) com conversas, membro, clientes com honorários e um espaço contábil; modos: setup | clean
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
ST = "/tmp/ui_iter245.json"

if sys.argv[1] == "setup":
    uid = f"user_TEST_w4{uuid.uuid4().hex[:6]}"
    now = datetime.now(timezone.utc)
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_UI Painel245", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    h = {"Authorization": f"Bearer {tok}"}
    oid = requests.post(f"{API}/offices", headers=h, json={"name": "TEST_UI Painel245", "kind": "escritorio"}, timeout=30).json()["office_id"]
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
    b = {"type": "ReceivedCallback", "phone": "5531966660003", "messageId": f"TESTu5x{uuid.uuid4().hex[:6]}", "fromMe": False, "momment": int(time.time() * 1000) + 5,
         "text": {"message": "Oi, sou eu de novo"}}
    requests.post(f"{API}/whatsapp/entrada/{oid}/{seg}", json=b, timeout=30)
    print(requests.post(f"{API}/office/whatsapp/conversas/5531966660003/cadastrar", headers=h, json={"name": "TEST Joana Lima"}, timeout=30).text)
    for nm, et, hn in (("TEST_P1", "triagem", 1200), ("TEST_P2", "documentacao", 3500), ("TEST_P3", "analise", 2000)):
        requests.post(f"{API}/office/crm/clientes", headers=h, json={"name": nm, "etapa": et, "honorarios": hn}, timeout=30)
    mem = f"user_TEST_m5{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": mem, "email": f"{mem.lower()}@exemplo.com", "name": "TEST_UI Membro245", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    db.office_members.insert_one({"office_id": oid, "user_id": mem, "email": f"{mem.lower()}@exemplo.com", "role": "advogado", "status": "ativo", "created_at": now})
    mtok = jwt.encode({"sub": mem, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    cu = f"user_TEST_c5{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": cu, "email": f"{cu.lower()}@exemplo.com", "name": "TEST_UI Contabil245", "role": "patient", "created_at": now,
                         "perfil_inicial": "contabil", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    ctok = jwt.encode({"sub": cu, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    ch = {"Authorization": f"Bearer {ctok}"}
    coid = requests.post(f"{API}/offices", headers=ch, json={"name": "TEST_UI Contab245", "kind": "contabil"}, timeout=30).json()["office_id"]
    cgid = f"gr_TEST_{uuid.uuid4().hex[:10]}"
    db.credit_grants.insert_one({"grant_id": cgid, "office_id": coid, "tipo": "pacote", "prioridade": 2, "concedido": 5, "bonus": 0, "quantidade": 5,
                                 "valor_pago": 0.0, "origem": "TEST_iter245_ui", "ativo": True, "expira_em": None, "paid_at": now, "at": now})
    print(requests.post(f"{API}/office/crm/ativar", headers=ch, timeout=30).text)
    requests.post(f"{API}/office/crm/clientes", headers=ch, json={"name": "TEST_Empresa X", "etapa": "documentacao", "honorarios": 800}, timeout=30)
    db.offices.update_one({"office_id": oid}, {"$set": {"wa": None}})  # sem conexão (conversas ficam)
    out = {"uid": uid, "tok": tok, "oid": oid, "gid": gid, "seg": seg, "mem": mem, "mtok": mtok, "cu": cu, "ctok": ctok, "coid": coid, "cgid": cgid}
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
    db.users.delete_many({"user_id": {"$in": [s["uid"], s["mem"], s["cu"]]}})
    db.office_clients.delete_many({"office_id": s["coid"]})
    db.office_crm_contatos.delete_many({"office_id": s["coid"]})
    db.office_crm_cobrancas.delete_many({"office_id": s["coid"]})
    db.credit_grants.delete_one({"grant_id": s["cgid"]})
    db.office_members.delete_many({"office_id": s["coid"]})
    db.offices.delete_one({"office_id": s["coid"]})
    print("limpo")
