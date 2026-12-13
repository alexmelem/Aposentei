# Iter267 UI setup: código TEST com dono (conta TEST parceiro), rateio sintético, serviço simulacao-beneficio pago + leitura sintética do teste@.
# Uso: python ui_setup_iter267.py            -> imprime JSON {suf, adm, cli, par}
#      python ui_setup_iter267.py cleanup SUF -> apaga o que criou e restaura a simulação do teste@
import json
import os
import pickle
import sys
import uuid
from datetime import datetime, timedelta, timezone

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
sys.path.insert(0, "/app/backend/tests")
load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
B = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
UID = DB.users.find_one({"email": "teste@inssfacil.com"})["user_id"]
BK = "/tmp/iter267_sim_backup.pkl"

if len(sys.argv) > 2 and sys.argv[1] == "cleanup":
    suf = sys.argv[2]
    codes = [f"TESTUI{suf}", f"TESTUC{suf}"]
    print("promo", DB.promo_codes.delete_many({"code": {"$in": codes}}).deleted_count,
          "rateios", DB.rateios.delete_many({"code": {"$in": codes}}).deleted_count,
          "users", DB.users.delete_many({"user_id": f"user_TESTUI{suf}"}).deleted_count,
          "ped", DB.servico_pedidos.delete_many({"pedido_id": f"sp_TESTUI{suf}"}).deleted_count)
    pu = DB.users.find_one({"email": f"test_parc_ui_{suf.lower()}@exemplo.com"})
    if pu:
        DB.user_sessions.delete_many({"user_id": pu["user_id"]})
        DB.users.delete_one({"user_id": pu["user_id"]})
        print("parceiro removido")
    bk = pickle.load(open(BK, "rb"))
    if bk:
        DB.simulacoes.replace_one({"_id": bk["_id"]}, bk)
    else:
        DB.simulacoes.delete_many({"user_id": UID})
    print("simulacao restaurada")
    sys.exit(0)

import conftest  # noqa: E402,F401  (signup -> criar-conta por CPF)

suf = uuid.uuid4().hex[:5].upper()
pickle.dump(DB.simulacoes.find_one({"user_id": UID}), open(BK, "wb"))
lg = lambda e, p: requests.post(f"{B}/api/auth/login", json={"email": e, "password": p}).json()["session_token"]
adm, cli = lg("equipe@inssfacil.com", "EquipeINSS2026"), lg("teste@inssfacil.com", "teste123")
pe = f"test_parc_ui_{suf.lower()}@exemplo.com"
r = requests.Session().post(f"{B}/api/auth/signup", json={"email": pe, "password": "TestParc123!", "name": "TEST Parceiro UI", "accept_terms": True})
assert r.status_code == 200, r.text
par = lg(pe, "TestParc123!")
code = f"TESTUI{suf}"
r = requests.post(f"{B}/api/admin/promo-codes", headers={"Authorization": f"Bearer {adm}"},
                  json={"code": code, "pct": 10, "parceiro_nome": "TEST Dono UI", "parceiro_wallet": str(uuid.uuid4()), "rateio_pct": 10, "parceiro_email": pe})
assert r.status_code == 200, r.text
now = datetime.now(timezone.utc)
DB.users.insert_one({"user_id": f"user_TESTUI{suf}", "email": f"test_cliui_{suf.lower()}@exemplo.com", "name": "Carla Souza Lima", "promo_code": code, "promo_em": now, "created_at": now})
DB.rateios.insert_one({"payment_id": f"pay_TESTUI{suf}", "code": code, "valor": 19.9, "cliente_ref": f"user_TESTUI{suf}", "em": now})
DB.servico_pedidos.insert_one({"pedido_id": f"sp_TESTUI{suf}", "user_id": UID, "slug": "simulacao-beneficio", "nome": "TEST Simulação UI", "centavos": 0, "forma": "teste",
                               "status": "pago", "paid_at": now, "created_at": now, "teste_sem_cobranca": True})
tc = {"tc": 9000, "tc_ec": 8000}
DB.simulacoes.update_one({"user_id": UID}, {"$set": {"leitura": {"sexo": "feminino", "nascimento": "1968-05-10", "vinculos": [], "vinculos_ctps": [], "divergencias": [], "guias": {},
                                                                  "tem_ctps": False, "remuneracoes": [{"competencia": "01/2020", "valor": 2500.0}, {"competencia": "02/2020", "valor": 2600.0}],
                                                                  "tempo": {"cnis": tc, "com_carteira": tc, "so_na_carteira_meses": 0, "media_centavos": 255000, "media_80_centavos": 255000}}}},
                         upsert=True)
print(json.dumps({"suf": suf, "adm": adm, "cli": cli, "par": par, "code": code}))
