"""UI setup iter146: consumidor TEST_ com servico_pedidos 'pago' (simulacao-beneficio e preparacao-pericia) e dono TEST_ com escritório TEST_.
Uso: python ui_setup_iter146.py setup | cleanup. Grava /tmp/it146_ui.json (apaga só por id)."""
import json
import sys
import uuid
from datetime import datetime

sys.path.insert(0, "/app/backend/tests")
sys.path.insert(0, "/app/backend")
import conftest  # noqa: F401  (signup -> CPF + PIN)
import requests
from test_iter146_cobranca_simulador_vinculos_pericia import BASE, DB

F = "/tmp/it146_ui.json"
if (sys.argv[1:] or ["setup"])[0] == "cleanup":
    o = json.load(open(F))
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": o["pedidos"]}})
    for oid in o["offices"]:
        for c in ("offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log"):
            DB[c].delete_many({"office_id": oid})
    for uid in o["users"]:
        for c in ("simulacoes", "user_sessions", "espaco_ativo", "servico_pedidos"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    print("cleanup ok")
    sys.exit(0)
suf = uuid.uuid4().hex[:6]
o = {"users": [], "offices": [], "pedidos": []}
for nome in ("cons", "dono"):
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it146ui_{nome}_{suf}@exemplo.com", "password": "Teste123!", "name": f"TEST It146 UI {nome}", "accept_terms": True}, timeout=30)
    j = r.json()
    o["users"].append(j["user"]["user_id"])
    o[nome] = j["session_token"]
for slug in ("simulacao-beneficio", "preparacao-pericia"):
    pid = f"sp_test{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": o["users"][0], "slug": slug, "nome": f"TEST {slug}", "centavos": 100, "forma": "PIX", "status": "pago",
                                   "created_at": datetime.utcnow(), "paid_at": datetime.utcnow(), "isento": True})
    o["pedidos"].append(pid)
r = requests.post(f"{BASE}/offices", json={"name": f"TEST Escritório UI146 {suf}", "kind": "escritorio"}, headers={"Authorization": f"Bearer {o['dono']}"}, timeout=30)
o["offices"].append(r.json()["office_id"])
json.dump(o, open(F, "w"))
print(json.dumps(o))
