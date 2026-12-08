"""Iter188 UI setup (aba Clientes): cria pela API um cliente e um caso TEST_ no escritório de test_owner_desat e grava um resultado de motor
TEST_ no caso. Uso: python ui_setup_iter188_office.py [setup|cleanup] (ids em /tmp/ui188_office.json). Apaga só o que criou, por id."""
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = Path("/tmp/ui188_office.json")

if sys.argv[1] == "setup":
    t = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30).json()
    h = {"Authorization": f"Bearer {t.get('session_token') or t.get('token')}"}
    c = requests.post(f"{API}/office/clients", json={"name": "TEST_ Cliente 188", "contact": "11999990000"}, headers=h, timeout=30)
    print("client", c.status_code, c.text[:200])
    cid = c.json().get("client_id") or (c.json().get("client") or {}).get("client_id")
    k = requests.post(f"{API}/office/cases", json={"title": "TEST_ Caso 188", "client_id": cid}, headers=h, timeout=30)
    print("case", k.status_code, k.text[:200])
    case_id = k.json().get("case_id") or (k.json().get("case") or {}).get("case_id")
    case = db.office_cases.find_one({"case_id": case_id}, {"_id": 0, "office_id": 1})
    rid = "TEST_rid188_" + uuid.uuid4().hex[:6]
    db.motor_resultados.insert_one({"rid": rid, "slug": "conferencia-carta", "user_id": t["user"]["user_id"], "office_id": case["office_id"], "case_id": case_id,
                                    "dados": {}, "resultado": {"titulo": "TEST_ Conferência da carta", "resumo": [{"rotulo": "Situação", "valor": "TEST_ ok"}], "blocos": []},
                                    "em": datetime.now(timezone.utc)})
    F.write_text(json.dumps({"client_id": cid, "case_id": case_id, "rid": rid}))
    print(json.dumps({"client_id": cid, "case_id": case_id, "rid": rid}))
else:
    d = json.loads(F.read_text())
    print(db.motor_resultados.delete_one({"rid": d["rid"]}).deleted_count, db.office_cases.delete_one({"case_id": d["case_id"]}).deleted_count,
          db.office_clients.delete_one({"client_id": d["client_id"]}).deleted_count)
