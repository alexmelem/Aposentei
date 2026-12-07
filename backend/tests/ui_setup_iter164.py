"""UI setup iter164: dono TEST (escritório contábil) + 1 membro ativo + 5 prazos de auto para o PainelEspaco em /escritorio.
`python ui_setup_iter164.py limpar` apaga por id."""
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

import requests
from pymongo import MongoClient

BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui164.json"
if len(sys.argv) > 1 and sys.argv[1] == "limpar":
    o = json.load(open(F))
    for oid in o["offices"]:
        DB.assento_presenca.delete_many({"office_id": oid})
        DB.prazos_auto.delete_many({"office_id": oid})
        DB.audit_log.delete_many({"office_id": oid, "action": "assento_liberado"})
        for c in ("offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "office_invites", "motor_resultados"):
            DB[c].delete_many({"office_id": oid})
    for uid in o["users"]:
        for c in ("servico_pedidos", "user_sessions", "notifications", "motor_resultados"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    print("limpo", o)
    sys.exit(0)
suf = uuid.uuid4().hex[:6]


def _cpf():
    import random
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        t = sum(v * (len(n) + 1 - i) for i, v in enumerate(n))
        n.append(0 if t % 11 < 2 else 11 - t % 11)
    return "".join(map(str, n))


def conta(nome):
    r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": _cpf(), "nome": f"TEST It164 {nome}", "pin": "7391", "email": f"test_it164ui_{nome}_{suf}@example.com", "aceite": True}, timeout=30)
    j = r.json()
    DB.users.update_one({"user_id": j["user"]["user_id"]}, {"$set": {"phone": "11999990000", "perfil_inicial": "contabil"}})
    return j["user"]["user_id"], j["session_token"]


uid, tok = conta("dono")
h = {"Authorization": f"Bearer {tok}"}
requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
oid = requests.post(f"{BASE}/offices", json={"name": f"TEST It164 UI {suf}", "kind": "contabil"}, headers=h, timeout=30).json()["office_id"]
mu, mtok = conta("membro")
DB.office_members.insert_one({"office_id": oid, "user_id": mu, "email": f"test_it164ui_membro_{suf}@example.com", "role": "advogado", "status": "ativo", "created_at": datetime.utcnow()})
requests.get(f"{BASE}/office/processos", headers={"Authorization": f"Bearer {mtok}"}, timeout=30)  # membro ocupa assento
hoje = datetime.now(timezone(timedelta(hours=-3))).date()
for n, d in {"A30": 30, "B2": 2, "C7": 7, "DV3": -3, "E0": 0}.items():
    DB.prazos_auto.insert_one({"office_id": oid, "numero": f"T{suf}{n}", "contribuinte": f"TEST Empresa {n} Comércio de Materiais Ltda", "prazo": (hoje + timedelta(days=d)).isoformat(), "em": datetime.utcnow()})
o = {"users": [uid, mu], "offices": [oid], "token": tok, "mtoken": mtok, "suf": suf, "uid": uid, "mu": mu}
json.dump(o, open(F, "w"), default=str)
print(json.dumps(o))
