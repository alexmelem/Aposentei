# iter437 UI: cria cliente/caso TEST_ no escritório demo para testar Cálculo de atrasados e a petição; "clean" apaga só o que criou
import json
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
API = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
OFF, F = "of_demo_escritorio", "/tmp/iter437.json"

r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "529.982.247-25", "senha": "Revisao2026"}, timeout=30)
H = {"Authorization": f"Bearer {r.json()['session_token']}"}
requests.post(f"{API}/espacos/ativo", json={"office_id": OFF}, headers=H, timeout=30)
if sys.argv[1] == "setup":
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_ i437 UI"}, timeout=30).json()["client_id"]
    cs = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i437 UI caso"}, timeout=30).json()["case_id"]
    json.dump({"token": r.json()["session_token"], "cli": cli, "caso": cs}, open(F, "w"))
    print(json.load(open(F)))
else:
    d = json.load(open(F))
    db.atrasados_calc.delete_many({"chave": f"o:{OFF}", "caso_id": d["caso"]})
    db.office_client_docs.delete_many({"office_id": OFF, "client_id": d["cli"]})
    print(requests.delete(f"{API}/office/cases/{d['caso']}", headers=H, timeout=30).status_code,
          requests.delete(f"{API}/office/clients/{d['cli']}", headers=H, timeout=30).status_code)
