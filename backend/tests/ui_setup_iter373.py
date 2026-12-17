# Iter373 UI setup: cliente TEST_ + caso com tempo e salários no escritório do test_owner_desat. Uso: setup | clean
import json
import os
import sys

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

if sys.argv[1] == "setup":
    tok = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30).json()["session_token"]
    H = {"Authorization": f"Bearer {tok}"}
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_i373ui Carlos"}, timeout=30).json()["client_id"]
    cid = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i373ui Aposentadoria"}, timeout=30).json()["case_id"]
    requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json={"modo": "periodos", "tempo_direto_dias": 0, "nascimento": "1958-05-10", "sexo": "M", "deficiencia_alvo": "",
                 "periodos": [{"pid": "m1", "inicio": "1985-01-01", "fim": "2005-12-31", "empresa": "TEST Metal Ltda", "tipo": "comum"},
                              {"pid": "m2", "inicio": "2006-01-01", "fim": "2022-12-31", "empresa": "TEST Beta SA", "tipo": "comum"}]})
    itens = [{"sid": f"s{a}{m:02d}", "competencia": f"{m:02d}/{a}", "valor": 3000 + (a - 2015) * 50, "empresa": "TEST Beta SA"} for a in range(2015, 2023) for m in range(1, 13)]
    requests.put(f"{API}/casos/{cid}/salarios", headers=H, timeout=60, json={"regra": "ec103", "itens": itens})
    out = {"token": tok, "cli": cli, "caso": cid}
    json.dump(out, open("/tmp/iter373.json", "w"))
    print(out)
else:
    d = json.load(open("/tmp/iter373.json"))
    db.casos_periodos.delete_many({"caso_id": d["caso"]})
    db.casos_salarios.delete_many({"caso_id": d["caso"]})
    db.office_cases.delete_one({"case_id": d["caso"]})
    db.office_clients.delete_one({"client_id": d["cli"]})
    print("clean ok")
