# Iter378 debug: sequência de PUT da pensão e linhas de office_agenda (pensao90) do caso TEST_
import os
from datetime import datetime, timedelta, timezone

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
HOJE = (datetime.now(timezone.utc) - timedelta(hours=3)).date()
OB = HOJE - timedelta(days=30)
H = {"Authorization": "Bearer " + requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30).json()["session_token"]}
cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_i378dbg"}, timeout=30).json()["client_id"]
cid = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i378dbg"}, timeout=30).json()["case_id"]


def put(**kw):
    b = {"ativo": True, "obito": OB.isoformat(), "nome": "", "dependentes": [], **kw}
    r = requests.put(f"{API}/casos/{cid}/periodos/pensao", headers=H, json=b, timeout=30)
    rows = list(db.office_agenda.find({"ref": f"pensao90:{cid}"}, {"_id": 0, "data": 1, "removido_em": 1, "criado_em": 1}))
    print(kw, r.status_code, [(x["data"], bool(x.get("removido_em")), str(x.get("criado_em"))[:19]) for x in rows])


try:
    put()
    put(ativo=False)
    put()
    put(obito="")
    put(obito=(OB - timedelta(days=1)).isoformat())
    put(obito=(HOJE - timedelta(days=100)).isoformat())
    put(obito=(OB - timedelta(days=1)).isoformat())
finally:
    db.office_agenda.delete_many({"ref": {"$in": [f"pensao90:{cid}", f"pensao180:{cid}"]}})
    db.casos_periodos.delete_many({"caso_id": cid})
    db.office_cases.delete_one({"case_id": cid})
    db.office_clients.delete_one({"client_id": cli})
