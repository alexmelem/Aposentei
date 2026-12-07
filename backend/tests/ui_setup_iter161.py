"""UI setup iter161: conta TEST contábil com escritório e créditos (para /espaco-servico/mapa-auto-infracao). `python ui_setup_iter161.py limpar` apaga por id."""
import json
import os
import sys
import uuid
from datetime import datetime

import requests
from pymongo import MongoClient

BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui161.json"
if len(sys.argv) > 1 and sys.argv[1] == "limpar":
    o = json.load(open(F))
    for oid in o["offices"]:
        DB.lembretes_planejamento.delete_many({"office_id": oid})
        DB.motor_resultados.delete_many({"office_id": oid})
        for c in ("assento_presenca", "offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "office_invites"):
            DB[c].delete_many({"office_id": oid})
    for uid in o["users"]:
        for c in ("servico_pedidos", "user_sessions", "notifications", "motor_resultados", "lembretes_planejamento"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    print("limpo", o)
    sys.exit(0)
suf = uuid.uuid4().hex[:6]
import random


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * (len(n) + 1 - i) for i, v in enumerate(n))
        n.append(0 if s % 11 < 2 else 11 - s % 11)
    return "".join(map(str, n))


r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": cpf(), "nome": "TEST It161 UI cont", "pin": "7391", "email": f"test_it161ui_cont_{suf}@exemplo.com", "aceite": True}, timeout=30)
j = r.json()
print(r.status_code, str(j)[:200])
uid = j["user"]["user_id"]
DB.users.update_one({"user_id": uid}, {"$set": {"perfil_inicial": "contabil"}})
h = {"Authorization": f"Bearer {j['session_token']}"}
requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
r = requests.post(f"{BASE}/offices", json={"name": f"TEST It161 UI cont {suf}", "kind": "contabil"}, headers=h, timeout=30)
oid = r.json()["office_id"]
DB.credit_grants.insert_one({"grant_id": f"gr_test_{oid}", "office_id": oid, "tipo": "avulso", "prioridade": 2, "concedido": 100, "bonus": 0, "quantidade": 100,
                             "valor_pago": 0.0, "origem": "TEST_it161ui", "ativo": True, "expira_em": None, "paid_at": datetime.utcnow(), "at": datetime.utcnow()})
u = requests.post(f"{BASE}/espaco/servico/mapa-auto-infracao/usar", json={"key": f"test_{suf}_auto"}, headers=h, timeout=30)
o = {"users": [uid], "offices": [oid], "token": j["session_token"], "usar": u.status_code}
json.dump(o, open(F, "w"))
print(json.dumps(o))
