# Iter345 UI: semeia/limpa OAB + cliente/caso TEST_ + 2 publicações (com e sem vínculo) no escritório de /tmp/iter341.json. modos: seed | clean
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
st = json.load(open("/tmp/iter341.json"))
oid = st["escritorio"]["office_id"]
CLI, CASO = "oc_TEST_i345ui", "case_TEST_i345ui"
P1, P2 = "TEST_i345uiCom", "TEST_i345uiSem"
if sys.argv[1] == "seed":
    h = {"Authorization": f"Bearer {st['escritorio']['token']}", "X-Office-Id": oid}
    print("oab", requests.post(f"{API}/office/djen/oabs", headers=h, json={"numero": "123456", "uf": "SP", "apelido": "TEST_ Fulano"}, timeout=30).status_code)
    now = datetime.now(timezone.utc)
    hoje = datetime.now(timezone(timedelta(hours=-3))).date().isoformat()
    db.office_clients.update_one({"office_id": oid, "client_id": CLI}, {"$set": {"office_id": oid, "client_id": CLI, "name": "TEST_Maria Vinculo", "processo": "", "created_at": now}}, upsert=True)
    db.office_cases.update_one({"office_id": oid, "case_id": CASO}, {"$set": {"office_id": oid, "case_id": CASO, "client_id": CLI, "processo": "00034561120268260100", "title": "TEST_Caso Aposentadoria", "created_at": now}}, upsert=True)
    base = {"office_id": oid, "tribunal": "TJSP", "orgao": "2ª Vara Cível", "tipo": "Intimação", "disponibilizacao": hoje, "texto": "TEST_ intimação", "oab": "123456",
            "uf": "SP", "link": "", "hash": "", "em": now, "prazo_criado": False}
    db.djen_publicacoes.update_one({"office_id": oid, "id": P1}, {"$set": {**base, "id": P1, "processo": "0003456-11.2026.8.26.0100"}}, upsert=True)
    db.djen_publicacoes.update_one({"office_id": oid, "id": P2}, {"$set": {**base, "id": P2, "processo": "0009876-11.2026.8.26.0100"}}, upsert=True)
    print("seed", oid)
else:
    for p in (P1, P2):
        db.office_crm_tarefas.delete_many({"office_id": oid, "publicacao_id": p})
        db.djen_publicacoes.delete_one({"office_id": oid, "id": p})
    db.office_cases.delete_one({"office_id": oid, "case_id": CASO})
    db.office_clients.delete_one({"office_id": oid, "client_id": CLI})
    print("clean ok")
