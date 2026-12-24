"""UI setup iter452: tokens + código TEST do indicador teste@inssfacil.com. Uso: python ui_setup_iter452.py setup|clean"""
import os, sys, json, uuid, datetime, requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
B = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/iter452.json"
t = lambda e, p: requests.post(f"{B}/auth/login", json={"email": e, "password": p}).json()["session_token"]

if sys.argv[1] == "setup":
    adm, cli = t("equipe@inssfacil.com", "EquipeINSS2026"), t("teste@inssfacil.com", "teste123")
    code = "TSTUI" + uuid.uuid4().hex[:4].upper()
    r = requests.post(f"{B}/admin/promo-codes", headers={"Authorization": f"Bearer {adm}"}, json={"code": code, "pct": 5, "rateio_pct": 10, "parceiro_email": "teste@inssfacil.com"})
    assert r.status_code == 200, r.text
    rid = "rp_TEST" + uuid.uuid4().hex[:8]
    db.parceiro_repasses.insert_one({"repasse_id": rid, "code": code, "mes": "2026-11", "valor": 4.5, "status": "aguardando_nf", "criado_em": datetime.datetime.now(datetime.timezone.utc), "parceiro_user_id": r.json()["parceiro_user_id"]})
    db.rateios.insert_one({"payment_id": "pay_TEST" + uuid.uuid4().hex[:8], "code": code, "valor": 2.0, "em": datetime.datetime.now(datetime.timezone.utc), "status": "aguardando_nf", "repasse_id": None})
    json.dump({"adm": adm, "cli": cli, "code": code, "rid": rid}, open(F, "w"))
    print(json.dumps({"adm": adm, "cli": cli, "code": code, "rid": rid}))
else:
    d = json.load(open(F))
    db.rateios.delete_many({"code": d["code"]}); db.parceiro_repasses.delete_many({"code": d["code"]}); db.promo_codes.delete_one({"code": d["code"]})
    print("clean ok", d["code"])
