# Iter362 UI setup: 2 clientes TEST_ com caso no escritório do dono iter336 (rode antes ui_setup_iter336_apoio.py setup). Uso: setup | clean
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
ST = json.load(open("/tmp/iter336.json"))
H = {"Authorization": f"Bearer {ST['owner']['token']}"}
OID = ST["owner"]["office_id"]

if sys.argv[1] == "setup":
    out = {"token": ST["owner"]["token"], "clis": [], "casos": []}
    for nome in ("TEST_i362ui Ana", "TEST_i362ui Bruno"):
        cli = requests.post(f"{API}/office/clients", headers=H, json={"name": nome}, timeout=30).json()["client_id"]
        cid = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": f"{nome} Aposentadoria"}, timeout=30).json()["case_id"]
        out["clis"].append(cli)
        out["casos"].append(cid)
    requests.put(f"{API}/casos/{out['casos'][0]}/periodos", headers=H, timeout=30, json={"modo": "periodos", "tempo_direto_dias": 0, "nascimento": "1968-05-10",
                 "sexo": "M", "deficiencia_alvo": "", "periodos": [{"pid": "m1", "inicio": "1990-01-01", "fim": "2005-12-31", "empresa": "TEST Metal X Ltda", "tipo": "comum"},
                                                                   {"pid": "m2", "inicio": "2006-01-01", "fim": "2020-12-31", "empresa": "TEST Beta SA", "tipo": "comum"}]})
    json.dump(out, open("/tmp/iter362.json", "w"))
    print(out)
else:
    d = json.load(open("/tmp/iter362.json"))
    for c in d["casos"]:
        db.casos_periodos.delete_many({"caso_id": c})
        db.casos_salarios.delete_many({"caso_id": c})
        db.office_cases.delete_one({"case_id": c, "office_id": OID})
    if d.get("cnis"):
        db.office_client_cnis.delete_one({"doc_id": d["cnis"], "office_id": OID})
    for c in d["clis"]:
        db.office_client_docs.delete_many({"client_id": c, "office_id": OID, "filename": {"$regex": "^TEST_"}})
        db.office_clients.delete_one({"client_id": c, "office_id": OID})
    print("clean ok")
