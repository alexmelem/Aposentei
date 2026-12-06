"""UI setup iter150: 'cons' consumidor com simulacao-beneficio pago + simulação concluída (oferta) + leitura salva (vínculos);
'esc' dono de escritório e 'cont' dono de contabilidade. python ui_setup_iter150.py setup|cleanup. Apaga só por id (/tmp/it150_ui.json)."""
import json
import sys
import uuid
from datetime import datetime, timezone

sys.path.insert(0, "/app/backend/tests")
sys.path.insert(0, "/app/backend")
import conftest  # noqa: F401
import requests
from test_iter146_cobranca_simulador_vinculos_pericia import BASE, DB

F = "/tmp/it150_ui.json"
if (sys.argv[1:] or ["setup"])[0] == "cleanup":
    o = json.load(open(F))
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": o["pedidos"]}})
    DB.ppp_analyses.delete_many({"ppp_id": {"$in": o.get("ppp", [])}})
    for oid in o["offices"]:
        for c in ("offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "office_invites"):
            DB[c].delete_many({"office_id": oid})
    for uid in o["users"]:
        for c in ("simulacoes", "user_sessions", "espaco_ativo", "servico_pedidos", "notifications"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    print("cleanup ok")
    sys.exit(0)
suf = uuid.uuid4().hex[:6]
o = {"users": [], "pedidos": [], "offices": []}
for nome, perfil in (("cons", "consumidor"), ("esc", "escritorio"), ("cont", "contabil")):
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it150ui_{nome}_{suf}@exemplo.com", "password": "Teste123!", "name": f"TEST It150 UI {nome}", "accept_terms": True}, timeout=30)
    j = r.json()
    uid = j["user"]["user_id"]
    o["users"].append(uid)
    o[nome] = j["session_token"]
    DB.users.update_one({"user_id": uid}, {"$set": {"perfil_inicial": perfil}})
    h = {"Authorization": f"Bearer {j['session_token']}"}
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    if nome != "cons":
        r = requests.post(f"{BASE}/offices", json={"name": f"TEST It150 UI {nome} {suf}", "kind": perfil}, headers=h, timeout=30)
        o["offices"].append(r.json()["office_id"])
pid = f"sp_test{uuid.uuid4().hex[:8]}"
DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": o["users"][0], "slug": "simulacao-beneficio", "nome": "TEST simulacao", "centavos": 100, "forma": "PIX",
                               "status": "pago", "created_at": datetime.utcnow(), "paid_at": datetime.utcnow()})
o["pedidos"].append(pid)
vinc = [{"empregador": "TEST PADARIA PAO BOM LTDA", "inicio": "2018-02-01", "fim": "2020-12-31", "ultima": "2020-12-01", "fonte": "cnis"},
        {"empregador": "TEST METALURGICA ALFA LTDA", "inicio": "2021-03-01", "fim": None, "ultima": "2023-06-01", "fonte": "cnis"},
        {"empregador": "TEST LOJA BETA", "inicio": "2024-01-01", "fim": "2024-12-31", "ultima": None, "fonte": "ctps"}]
leitura = {"nascimento": "1968-05-10", "sexo": "F", "tem_ctps": True, "divergencias": [], "vinculos": vinc, "vinculos_ctps": [],
           "remuneracoes": [{"competencia": "01/2019", "valor": 2000.0}],
           "tempo": {"cnis": {"tc": 63, "tc_ec": 22}, "com_carteira": {"tc": 75, "tc_ec": 22}, "so_na_carteira_meses": 12,
                     "media_centavos": 322434, "media_nominal_centavos": 242000, "corrigido_ate": "10/2026"}, "lido_em": datetime.now(timezone.utc).isoformat()}
DB.simulacoes.insert_one({"user_id": o["users"][0], "leitura": leitura, "resultado": {"TEST": True}, "em": datetime.now(timezone.utc)})
json.dump(o, open(F, "w"))
print(json.dumps(o))
