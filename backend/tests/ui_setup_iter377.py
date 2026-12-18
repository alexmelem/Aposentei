# Iter377 UI setup: cliente + caso TEST_ no escritório de test_owner_desat com pensão ativa (vazia) para PensaoExtras. Uso: setup | clean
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
ST = "/tmp/iter377.json"

if sys.argv[1] == "setup":
    tok = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30).json()["session_token"]
    H = {"Authorization": f"Bearer {tok}"}
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_i377ui Pensao", "contact": "(11) 98765-4321"}, timeout=30).json()["client_id"]
    cid = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i377ui Pensao"}, timeout=30).json()["case_id"]
    requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json={"modo": "periodos", "tempo_direto_dias": 0, "nascimento": "", "sexo": "", "deficiencia_alvo": "",
                 "periodos": [{"pid": "p1", "inicio": "1990-01-01", "fim": "2023-12-31", "empresa": "TEST Alfa", "tipo": "comum"}]})
    itens = [{"sid": f"s{a}{m:02d}", "competencia": f"{m:02d}/{a}", "valor": 3000, "empresa": "TEST Alfa"} for a in range(2015, 2024) for m in range(1, 13)]
    requests.put(f"{API}/casos/{cid}/salarios", headers=H, timeout=60, json={"regra": "ec103", "itens": itens})
    requests.put(f"{API}/casos/{cid}/periodos/pensao", headers=H, timeout=30, json={"ativo": True, "obito": "", "nome": "", "dependentes": []})
    out = {"token": tok, "cli": cli, "caso": cid}
    json.dump(out, open(ST, "w"))
    print({"cli": cli, "caso": cid})
else:
    d = json.load(open(ST))
    db.casos_periodos.delete_many({"caso_id": d["caso"]})
    db.casos_salarios.delete_many({"caso_id": d["caso"]})
    db.office_agenda.delete_many({"ref": {"$in": [f"pensao90:{d['caso']}", f"pensao180:{d['caso']}"]}})  # iter378: prazos da pensão no calendário
    db.office_cases.delete_one({"case_id": d["caso"]})
    n = db.office_client_docs.delete_many({"client_id": d["cli"]}).deleted_count
    db.office_clients.delete_one({"client_id": d["cli"], "name": {"$regex": "^TEST_i377ui"}})
    print("clean ok, docs", n)
