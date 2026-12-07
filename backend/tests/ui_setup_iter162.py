"""UI setup iter162: conta TEST contábil com escritório e créditos (para /espaco-servico/mapa-auto-infracao). `python ui_setup_iter162.py limpar` apaga por id."""
import json
import os
import sys
import uuid
from datetime import datetime

import requests
from pymongo import MongoClient

BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui162.json"
if len(sys.argv) > 1 and sys.argv[1] == "limpar":
    o = json.load(open(F))
    for oid in o["offices"]:
        DB.propostas_envios.delete_many({"office_id": oid})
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


r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": cpf(), "nome": "TEST It162 UI cont", "pin": "7391", "email": f"test_it162ui_cont_{suf}@exemplo.com", "aceite": True}, timeout=30)
j = r.json()
print(r.status_code, str(j)[:200])
uid = j["user"]["user_id"]
DB.users.update_one({"user_id": uid}, {"$set": {"perfil_inicial": "contabil"}})
h = {"Authorization": f"Bearer {j['session_token']}"}
requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
r = requests.post(f"{BASE}/offices", json={"name": f"TEST It162 UI cont {suf}", "kind": "contabil"}, headers=h, timeout=30)
oid = r.json()["office_id"]
DB.credit_grants.insert_one({"grant_id": f"gr_test_{oid}", "office_id": oid, "tipo": "avulso", "prioridade": 2, "concedido": 100, "bonus": 0, "quantidade": 100,
                             "valor_pago": 0.0, "origem": "TEST_it162ui", "ativo": True, "expira_em": None, "paid_at": datetime.utcnow(), "at": datetime.utcnow()})
u = requests.post(f"{BASE}/espaco/servico/mapa-auto-infracao/usar", json={"key": f"test_{suf}_auto"}, headers=h, timeout=30)
u2 = requests.post(f"{BASE}/espaco/servico/planejamento-empresario/usar", json={"key": f"test_{suf}_plan"}, headers=h, timeout=30)
PLAN = {"cliente": f"TEST_Empresario UI {suf}", "objetivo": "valor", "sexo": "m", "nascimento": "10/05/1975", "tempo_anos": "20", "tempo_meses": "0",
        "media_atual": "4000", "valor_desejado": "4500", "forma": "pro_labore", "contribuicao_atual": "3000", "simples": "sim"}
p1 = requests.post(f"{BASE}/office/motores/planejamento-empresario", json={"dados": PLAN}, headers=h, timeout=60)
# consumidor com o planejamento pago
r2 = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": cpf(), "nome": "TEST It162 UI cons", "pin": "7391", "email": f"test_it162ui_cons_{suf}@exemplo.com", "aceite": True}, timeout=30)
j2 = r2.json()
cuid = j2["user"]["user_id"]
requests.post(f"{BASE}/me/private-ack", headers={"Authorization": f"Bearer {j2['session_token']}"}, timeout=30)
DB.servico_pedidos.insert_one({"pedido_id": f"TEST_ped_ui_{suf}", "user_id": cuid, "slug": "planejamento-empresario", "status": "pago", "valor": 0, "criado_em": datetime.utcnow()})
o = {"users": [uid, cuid], "offices": [oid], "token": j["session_token"], "ctoken": j2["session_token"], "usar": [u.status_code, u2.status_code, p1.status_code], "cliente": PLAN["cliente"], "suf": suf}
json.dump(o, open(F, "w"))
print(json.dumps(o))
