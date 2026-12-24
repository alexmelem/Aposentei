"""Iter451 UI setup: TEST promo code owned by teste@inssfacil.com with one repasse aguardando_nf. Usage: setup | clean"""
import os, sys, json, uuid, requests
from datetime import datetime
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv('/app/frontend/.env'); load_dotenv('/app/backend/.env')
B = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
F = "/tmp/iter451.json"


def tok(e, p):
    j = requests.post(f"{B}/auth/login", json={"email": e, "password": p}).json()
    return j.get("session_token") or j.get("token") or j.get("access_token")


if sys.argv[1] == "setup":
    adm, cli = tok("equipe@inssfacil.com", "EquipeINSS2026"), tok("teste@inssfacil.com", "teste123")
    code = "TSTUI" + uuid.uuid4().hex[:4].upper()
    r = requests.post(f"{B}/admin/promo-codes", headers={"Authorization": f"Bearer {adm}"}, json={"code": code, "pct": 5, "rateio_pct": 10, "parceiro_email": "teste@inssfacil.com", "parceiro_nome": "TEST UI"})
    r.raise_for_status()
    rid = "rp_TEST" + uuid.uuid4().hex[:8]
    db.parceiro_repasses.insert_one({"repasse_id": rid, "code": code, "mes": "2026-12", "valor": 33.3, "status": "aguardando_nf", "criado_em": datetime.utcnow(), "parceiro_user_id": r.json()["parceiro_user_id"], "pagamentos": []})
    json.dump({"adm": adm, "cli": cli, "code": code, "rid": rid}, open(F, "w"))
    print(code, rid)
else:
    d = json.load(open(F))
    codes = [d["code"]] + [c for c in sys.argv[2:]]
    for c in codes:
        print(c, db.promo_codes.delete_one({"code": c}).deleted_count, db.parceiro_repasses.delete_many({"code": c, "repasse_id": d["rid"]}).deleted_count)
    print(db.parceiro_repasses.delete_one({"repasse_id": d["rid"]}).deleted_count)
