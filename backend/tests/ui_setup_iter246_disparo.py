# Iter246 UI: espaço TEST (CRM ativo) com clientes em Pós-atendimento e membro; modos: setup | nowa | semcredito | evo | clean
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
ST = "/tmp/ui_iter246.json"


def _tok(uid):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")


def _user(uid, nome):
    now = datetime.now(timezone.utc)
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": nome, "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})


mode = sys.argv[1]
if mode == "setup":
    uid, mem = f"user_TEST_u6{uuid.uuid4().hex[:6]}", f"user_TEST_m6{uuid.uuid4().hex[:6]}"
    _user(uid, "TEST_UI Disparo246")
    _user(mem, "TEST_UI Membro246")
    tok = _tok(uid)
    h = {"Authorization": f"Bearer {tok}"}
    oid = requests.post(f"{API}/offices", headers=h, json={"name": "TEST_UI Disparo246", "kind": "escritorio"}, timeout=30).json()["office_id"]
    now = datetime.now(timezone.utc)
    gid = f"gr_TEST_{uuid.uuid4().hex[:10]}"
    db.credit_grants.insert_one({"grant_id": gid, "office_id": oid, "tipo": "pacote", "prioridade": 2, "concedido": 6, "bonus": 0, "quantidade": 6,
                                 "valor_pago": 0.0, "origem": "TEST_iter246_ui", "ativo": True, "expira_em": None, "paid_at": now, "at": now})
    print(requests.post(f"{API}/office/crm/ativar", headers=h, timeout=30).text)
    for nm, et, ph in (("TEST Ana Ativa", "ativo", "11977770001"), ("TEST Bruno Ativo", "ativo", "11977770002"), ("TEST Sem Fone", "ativo", ""),
                       ("TEST Carla Final", "concluido", "11977770003"), ("TEST Davi Triagem", "triagem", "11977770004")):
        requests.post(f"{API}/office/crm/clientes", headers=h, json={"name": nm, "etapa": et, "whatsapp": ph}, timeout=30)
    db.office_members.insert_one({"office_id": oid, "user_id": mem, "email": f"{mem.lower()}@exemplo.com", "role": "advogado", "status": "ativo", "created_at": now})
    out = {"uid": uid, "tok": tok, "oid": oid, "gid": gid, "mem": mem, "mtok": _tok(mem)}
    json.dump(out, open(ST, "w"))
    print(json.dumps(out))
else:
    s = json.load(open(ST))
    oid = s["oid"]
    if mode == "nowa":
        db.offices.update_one({"office_id": oid}, {"$set": {"wa": None}})
    elif mode == "semcredito":
        db.credit_grants.update_one({"grant_id": s["gid"]}, {"$set": {"quantidade": 0}})
        db.offices.update_one({"office_id": oid}, {"$set": {"wa": {"provedor": "evolution", "instance": f"aposentei_{oid}", "segredo": "TESTx"},
                                                            "wa_evo_ate": datetime.now(timezone.utc) - timedelta(days=1), "wa_evo_renovar": True}})
    elif mode == "evo":
        db.offices.update_one({"office_id": oid}, {"$set": {"wa": {"provedor": "evolution", "instance": f"aposentei_{oid}", "segredo": "TESTx"},
                                                            "wa_evo_ate": datetime.now(timezone.utc) + timedelta(days=10), "wa_evo_renovar": True}})
    elif mode == "state":
        print(list(db.office_crm_disparos.find({"office_id": oid}, {"_id": 0, "status": 1, "falhas": 1, "enviados": 1, "texto": 1})))
    else:
        cl = [c["client_id"] for c in db.office_clients.find({"office_id": oid}, {"client_id": 1})]
        for col in ("office_clients", "office_crm_contatos", "office_crm_cobrancas", "office_wa_msgs", "office_wa_conversas", "office_crm_disparos",
                    "office_crm_tarefas", "office_members"):
            db[col].delete_many({"office_id": oid})
        db.office_cases.delete_many({"client_id": {"$in": cl}})
        db.credit_grants.delete_many({"office_id": oid})
        db.offices.delete_one({"office_id": oid})
        db.users.delete_many({"user_id": {"$in": [s["uid"], s["mem"]]}})
        print("limpo")
