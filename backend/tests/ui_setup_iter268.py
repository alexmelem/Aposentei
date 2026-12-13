# Iter268 UI setup: códigos TEST com e-mail de dono sem conta (painel), convite para conta TEST criada por CPF+PIN e
# serviço simulacao-beneficio pago para essa conta (modo manual). Uso: python ui_setup_iter268.py | cleanup SUF
import json
import os
import random
import sys
import uuid
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
B = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

if len(sys.argv) > 2 and sys.argv[1] == "cleanup":
    suf = sys.argv[2]
    codes = [f"TESTUV{suf}", f"TESTUW{suf}"]
    print("promo", DB.promo_codes.delete_many({"code": {"$in": codes}}).deleted_count)
    st = json.load(open(f"/tmp/iter268_{suf}.json"))
    for uid in st["uids"]:
        DB.user_sessions.delete_many({"user_id": uid}); DB.simulacoes.delete_many({"user_id": uid}); DB.users.delete_one({"user_id": uid})
    print("ped", DB.servico_pedidos.delete_many({"pedido_id": f"sp_TESTUV{suf}"}).deleted_count, "users", len(st["uids"]))
    sys.exit(0)


def cpf():
    while True:
        n = [random.randint(0, 9) for _ in range(9)]
        for _ in range(2):
            d = (sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1))) * 10) % 11
            n.append(0 if d == 10 else d)
        c = "".join(map(str, n))
        if len(set(c)) > 1 and not DB.users.find_one({"cpf": c}):
            return c


suf = uuid.uuid4().hex[:5].upper()
adm = requests.post(f"{B}/api/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}).json()["session_token"]
H = {"Authorization": f"Bearer {adm}"}
ep = f"test_cvui_{suf.lower()}@exemplo.com"
c1, c2 = f"TESTUV{suf}", f"TESTUW{suf}"
for code, em in [(c1, f"test_cvpanel_{suf.lower()}@exemplo.com"), (c2, ep)]:
    r = requests.post(f"{B}/api/admin/promo-codes", headers=H, json={"code": code, "pct": 10, "parceiro_nome": "Joana Teste", "parceiro_wallet": str(uuid.uuid4()), "rateio_pct": 10, "parceiro_email": em})
    assert r.status_code == 200, r.text
link = requests.post(f"{B}/api/admin/promo-codes/{c2}/convite", headers=H).json()["link"]
cp = cpf()
r = requests.post(f"{B}/api/auth/pin/criar-conta", json={"cpf": cp, "nome": "TEST Joana Parceira", "pin": "482913", "email": ep, "aceite": True})
assert r.status_code == 200, r.text
uid, tok = r.json()["user"]["user_id"], r.json()["session_token"]
now = datetime.now(timezone.utc)
DB.users.update_one({"user_id": uid}, {"$set": {"perfil_inicial": "anterior", "ia_consent_at": now, "phone": "11999990000"}})
DB.servico_pedidos.insert_one({"pedido_id": f"sp_TESTUV{suf}", "user_id": uid, "slug": "simulacao-beneficio", "status": "pago", "paid_at": now, "created_at": now,
                               "centavos": 0, "forma": "teste", "teste_sem_cobranca": True})
out = {"suf": suf, "adm": adm, "tok": tok, "uid": uid, "c1": c1, "c2": c2, "link": link, "token": link.rsplit("/", 1)[1], "cpf": cp, "uids": [uid]}
json.dump(out, open(f"/tmp/iter268_{suf}.json", "w"))
print(json.dumps(out))
