"""UI setup iter148: 'pago' = consumidor TEST_ com pedidos pagos (simulacao, revisao, pagamento-nao-recebido); 'nopay' = consumidor sem pedidos;
'emp' e 'cont' = perfis empresa e contabil. Uso: python ui_setup_iter148.py setup | cleanup. Grava /tmp/it148_ui.json (apaga só por id)."""
import json
import sys
import uuid
from datetime import datetime

sys.path.insert(0, "/app/backend/tests")
sys.path.insert(0, "/app/backend")
import conftest  # noqa: F401  (signup -> CPF + PIN)
import requests
from test_iter146_cobranca_simulador_vinculos_pericia import BASE, DB

F = "/tmp/it148_ui.json"
if (sys.argv[1:] or ["setup"])[0] == "cleanup":
    o = json.load(open(F))
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": o["pedidos"]}})
    DB.documents.delete_many({"doc_id": {"$in": o.get("docs", [])}})
    for uid in o["users"]:
        for c in ("simulacoes", "user_sessions", "espaco_ativo", "servico_pedidos", "revisoes_consumidor", "pagamentos_consumidor", "notifications"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    print("cleanup ok")
    sys.exit(0)
suf = uuid.uuid4().hex[:6]
o = {"users": [], "pedidos": []}
for nome, perfil in (("pago", "consumidor"), ("nopay", "consumidor"), ("emp", "empresa"), ("cont", "contabil")):
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it148ui_{nome}_{suf}@exemplo.com", "password": "Teste123!", "name": f"TEST It148 UI {nome}", "accept_terms": True}, timeout=30)
    j = r.json()
    uid = j["user"]["user_id"]
    o["users"].append(uid)
    o[nome] = j["session_token"]
    DB.users.update_one({"user_id": uid}, {"$set": {"perfil_inicial": perfil}})
    requests.post(f"{BASE}/me/private-ack", headers={"Authorization": f"Bearer {j['session_token']}"}, timeout=30)
for slug in ("simulacao-beneficio", "revisao-beneficio", "pagamento-nao-recebido"):
    pid = f"sp_test{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": o["users"][0], "slug": slug, "nome": f"TEST {slug}", "centavos": 100, "forma": "PIX", "status": "pago",
                                   "created_at": datetime.utcnow(), "paid_at": datetime.utcnow()})
    o["pedidos"].append(pid)
json.dump(o, open(F, "w"))
print(json.dumps(o))
