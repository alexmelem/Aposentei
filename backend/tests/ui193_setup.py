import os, sys, uuid, json
from datetime import datetime
import requests
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = "/tmp/ui193_state.json"
if sys.argv[1] == "setup":
    suf = uuid.uuid4().hex[:6]
    import random
    n = [random.randint(0, 9) for _ in range(9)]
    for k in (10, 11):
        v = sum(a * b for a, b in zip(n, range(k, 1, -1))) * 10 % 11 % 10
        n.append(v)
    cpf = "".join(map(str, n))
    r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": cpf, "nome": "TEST It193 UI", "pin": "482913", "email": f"test_it193_ui_{suf}@exemplo.com", "aceite": True}, timeout=30)
    print(r.status_code, r.text[:300]); tok, uid = r.json()["session_token"], r.json()["user"]["user_id"]
    h = {"Authorization": f"Bearer {tok}"}
    o = requests.post(f"{BASE}/offices", json={"name": f"TEST It193 UI {suf}", "kind": "contabil"}, headers=h, timeout=30).json()
    oid = o["office_id"]
    DB.credit_grants.insert_one({"grant_id": f"gr_test193ui_{oid}", "office_id": oid, "tipo": "avulso", "prioridade": 2, "concedido": 400, "bonus": 0, "quantidade": 400,
                                 "valor_pago": 0.0, "origem": "TEST_it193ui", "ativo": True, "expira_em": None, "paid_at": datetime.utcnow(), "at": datetime.utcnow()})
    pg = requests.get(f"{BASE}/espaco/servico/planejamento-empresario/pagina", headers=h, timeout=30)
    print(pg.status_code, json.dumps(pg.json().get("trava"))[:200], pg.json().get("motor"))
    json.dump({"tok": tok, "uid": uid, "oid": oid}, open(ST, "w"))
    print("TOKEN", tok)
else:
    s = json.load(open(ST))
    oid, uid = s["oid"], s["uid"]
    DB.motor_resultados.delete_many({"office_id": oid})
    for c in ("assento_presenca", "offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "office_invites", "teste_gratis"):
        DB[c].delete_many({"office_id": oid})
    for c in ("servico_pedidos", "user_sessions", "notifications", "motor_resultados"):
        DB[c].delete_many({"user_id": uid})
    DB.users.delete_one({"user_id": uid})
    print("cleaned", oid, uid)
