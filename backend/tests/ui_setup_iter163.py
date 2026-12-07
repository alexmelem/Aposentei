"""UI setup iter163: conta TEST contábil com escritório, um planejamento e 3 envios (aceito, lembrete, simples) para /espaco-servico/planejamento-empresario.
`python ui_setup_iter163.py limpar` apaga por id."""
import json
import os
import random
import sys
import uuid
from datetime import datetime, timedelta

import requests
from pymongo import MongoClient

BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui163.json"
if len(sys.argv) > 1 and sys.argv[1] == "limpar":
    o = json.load(open(F))
    DB.propostas_envios.delete_many({"envio_id": {"$in": o["envios"]}})
    for oid in o["offices"]:
        DB.lembretes_planejamento.delete_many({"office_id": oid})
        DB.motor_resultados.delete_many({"office_id": oid})
        DB.prazos_auto.delete_many({"office_id": oid})
        for c in ("assento_presenca", "offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "office_invites"):
            DB[c].delete_many({"office_id": oid})
    for uid in o["users"]:
        for c in ("servico_pedidos", "user_sessions", "notifications", "motor_resultados", "lembretes_planejamento"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    print("limpo", o)
    sys.exit(0)
suf = uuid.uuid4().hex[:6]


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * (len(n) + 1 - i) for i, v in enumerate(n))
        n.append(0 if s % 11 < 2 else 11 - s % 11)
    return "".join(map(str, n))


r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": cpf(), "nome": "TEST It163 UI cont", "pin": "7391", "email": f"test_it163ui_{suf}@example.com", "aceite": True}, timeout=30)
j = r.json()
uid = j["user"]["user_id"]
DB.users.update_one({"user_id": uid}, {"$set": {"perfil_inicial": "contabil"}})
h = {"Authorization": f"Bearer {j['session_token']}"}
requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
oid = requests.post(f"{BASE}/offices", json={"name": f"TEST It163 UI cont {suf}", "kind": "contabil"}, headers=h, timeout=30).json()["office_id"]
DB.credit_grants.insert_one({"grant_id": f"gr_test_{oid}", "office_id": oid, "tipo": "avulso", "prioridade": 2, "concedido": 100, "bonus": 0, "quantidade": 100,
                             "valor_pago": 0.0, "origem": "TEST_it163ui", "ativo": True, "expira_em": None, "paid_at": datetime.utcnow(), "at": datetime.utcnow()})
requests.post(f"{BASE}/espaco/servico/planejamento-empresario/usar", json={"key": f"test_{suf}_plan"}, headers=h, timeout=30)
PLAN = {"cliente": f"TEST_Empresario UI {suf}", "objetivo": "valor", "sexo": "m", "nascimento": "10/05/1975", "tempo_anos": "20", "tempo_meses": "0",
        "media_atual": "4000", "valor_desejado": "4500", "forma": "pro_labore", "contribuicao_atual": "3000", "simples": "sim"}
rid = requests.post(f"{BASE}/office/motores/planejamento-empresario", json={"dados": PLAN}, headers=h, timeout=60).json()["rid"]
now = datetime.utcnow()
envs = []
for tipo, extra in (("aceito", {"status": "aceita", "aceite": {"em": now - timedelta(hours=1), "nome": "TEST Fulano Aceitou", "ip": "1.1.1.1", "navegador": "x", "pdf_sha256": "0" * 64}}),
                    ("lembrete", {"enviado_em": now - timedelta(days=6), "lembrete_em": now - timedelta(days=1), "lembrete_status": "enviado"}),
                    ("simples", {})):
    eid = f"pe_test{suf}{tipo}"
    DB.propostas_envios.insert_one({"envio_id": eid, "rid": rid, "office_id": oid, "por": uid, "email": f"test_{tipo}_{suf}@example.com", "cliente": PLAN["cliente"],
                                    "status": "enviado", "enviado_em": now - timedelta(hours=2), "aberturas": [], "lembrete_em": None, "aceite": None, **extra})
    envs.append(eid)
o = {"users": [uid], "offices": [oid], "envios": envs, "token": j["session_token"], "user": j["user"], "suf": suf}
json.dump(o, open(F, "w"), default=str)
print(json.dumps({"token": o["token"], "suf": suf, "oid": oid}))
