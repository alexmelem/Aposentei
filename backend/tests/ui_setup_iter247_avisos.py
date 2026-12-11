# Iter247 UI: espaço TEST com CRM ativo, Evolution simulado, disparo pausado (misto) e um "Não enviado"; modos: setup | state | clean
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
ST = "/tmp/ui_iter247.json"


def _tok(uid):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")


def _user(uid, nome):
    now = datetime.now(timezone.utc)
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": nome, "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})


def _d(n, st):
    return {"client_id": f"cl_TEST{uuid.uuid4().hex[:6]}", "nome": f"TEST Pessoa{n}", "phone": f"55119777701{n:02d}", "status": st}


mode = sys.argv[1]
if mode == "setup":
    uid, mem = f"user_TEST_u7{uuid.uuid4().hex[:6]}", f"user_TEST_m7{uuid.uuid4().hex[:6]}"
    _user(uid, "TEST_UI Avisos247")
    _user(mem, "TEST_UI Membro247")
    tok = _tok(uid)
    h = {"Authorization": f"Bearer {tok}"}
    oid = requests.post(f"{API}/offices", headers=h, json={"name": "TEST_UI Avisos247", "kind": "escritorio"}, timeout=30).json()["office_id"]
    now = datetime.now(timezone.utc)
    gid = f"gr_TEST_{uuid.uuid4().hex[:10]}"
    db.credit_grants.insert_one({"grant_id": gid, "office_id": oid, "tipo": "pacote", "prioridade": 2, "concedido": 6, "bonus": 0, "quantidade": 6,
                                 "valor_pago": 0.0, "origem": "TEST_iter247_ui", "ativo": True, "expira_em": None, "paid_at": now, "at": now})
    print(requests.post(f"{API}/office/crm/ativar", headers=h, timeout=30).text)
    for nm, et, ph in (("TEST Ana Ativa", "ativo", "11977770001"), ("TEST Davi Triagem", "triagem", "11977770004")):
        requests.post(f"{API}/office/crm/clientes", headers=h, json={"name": nm, "etapa": et, "whatsapp": ph}, timeout=30)
    db.office_members.insert_one({"office_id": oid, "user_id": mem, "email": f"{mem.lower()}@exemplo.com", "role": "advogado", "status": "ativo", "created_at": now})
    db.offices.update_one({"office_id": oid}, {"$set": {"wa": {"provedor": "evolution", "instance": f"aposentei_{oid}", "segredo": "TESTx"},
                                                        "wa_evo_ate": now + timedelta(days=10), "wa_evo_renovar": True}})
    dp = f"dp_TESTui{uuid.uuid4().hex[:6]}"
    ds = [_d(1, "enviado"), _d(2, "enviado"), _d(3, "pendente"), _d(4, "pendente"), _d(5, "pendente")]
    db.office_crm_disparos.insert_one({"disparo_id": dp, "office_id": oid, "texto": "TEST Olá {nome}, novidade pausada", "etapas": ["ativo"], "etapas_nomes": ["Ativo"],
                                       "destinos": ds, "total": 5, "enviados": 2, "falhas": 0, "status": "pausado", "motivo": "whatsapp_desconectado",
                                       "proximo_em": now, "por": uid, "criado_em": now})
    dn = f"dp_TESTui{uuid.uuid4().hex[:6]}"
    db.office_crm_disparos.insert_one({"disparo_id": dn, "office_id": oid, "texto": "TEST tudo falhou", "etapas": ["ativo"], "etapas_nomes": ["Ativo"],
                                       "destinos": [{**_d(6, "falha")}, {**_d(7, "falha")}], "total": 2, "enviados": 0, "falhas": 2, "status": "concluido",
                                       "proximo_em": now, "por": uid, "criado_em": now - timedelta(hours=1)})
    out = {"uid": uid, "tok": tok, "oid": oid, "gid": gid, "mem": mem, "mtok": _tok(mem), "dp": dp, "dn": dn}
    json.dump(out, open(ST, "w"))
    print(json.dumps(out))
else:
    s = json.load(open(ST))
    oid = s["oid"]
    if mode == "state":
        print(db.offices.find_one({"office_id": oid}, {"_id": 0, "crm_avisos": 1}))
        print(list(db.office_crm_disparos.find({"office_id": oid}, {"_id": 0, "disparo_id": 1, "status": 1, "motivo": 1, "enviados": 1, "falhas": 1,
                                                                  "destinos.status": 1})))
    else:
        cl = [c["client_id"] for c in db.office_clients.find({"office_id": oid}, {"client_id": 1})]
        for col in ("office_clients", "office_crm_contatos", "office_crm_cobrancas", "office_wa_msgs", "office_wa_conversas", "office_crm_disparos",
                    "office_crm_tarefas", "office_members"):
            db[col].delete_many({"office_id": oid})
        db.office_cases.delete_many({"client_id": {"$in": cl}})
        db.credit_grants.delete_many({"office_id": oid})
        db.offices.delete_one({"office_id": oid})
        db.users.delete_many({"user_id": {"$in": [s["uid"], s["mem"]]}})
        print("clean ok")
