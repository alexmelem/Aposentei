# iter449 UI setup: token demo (Jurídico ativo) + cliente TEST_ sem caso. Uso: python ui_setup_iter449.py setup|clean
import json
import os
import sys
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
OF = "of_demo_escritorio"
F = "/tmp/iter449.json"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

if sys.argv[1] == "setup":
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "52998224725", "senha": "Revisao2026"}).json()
    tok = r.get("session_token") or r.get("token")
    h = {"Authorization": f"Bearer {tok}"}
    print(requests.post(f"{API}/espacos/ativo", json={"office_id": OF}, headers=h).status_code)
    cid = requests.post(f"{API}/office/clients", json={"name": "TEST_UI449 Cliente"}, headers=h).json()["client_id"]
    json.dump({"tok": tok, "cid": cid}, open(F, "w"))
    print(cid)
else:
    d = json.load(open(F))
    cases = [c["case_id"] for c in db.office_cases.find({"office_id": OF, "client_id": d["cid"]}, {"case_id": 1})]
    db.casos_periodos.delete_many({"caso_id": {"$in": cases}})
    db.office_cases.delete_many({"office_id": OF, "client_id": d["cid"]})
    db.servicos_cliente.delete_many({"office_id": OF, "client_id": d["cid"]})
    db.office_client_docs.delete_many({"office_id": OF, "client_id": d["cid"]})
    db.office_clients.delete_one({"office_id": OF, "client_id": d["cid"], "name": {"$regex": "^TEST_"}})
    print("limpo", cases)
