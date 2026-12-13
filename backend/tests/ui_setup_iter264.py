# Iter264 UI setup: cliente TEST_ no escritório de teste com CNIS sintético lido (leitura gravada no banco). Uso: python ui_setup_iter264.py [cleanup <cid>]
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
sys.path.insert(0, "/app/backend/tests")
load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
B = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

if len(sys.argv) > 2 and sys.argv[1] == "cleanup":
    cid = sys.argv[2]
    c = DB.office_clients.find_one({"client_id": cid, "name": {"$regex": "^TEST_"}})
    if c:
        print(DB.office_client_docs.delete_many({"client_id": cid, "office_id": c["office_id"]}).deleted_count,
              DB.office_client_cnis.delete_many({"client_id": cid, "office_id": c["office_id"]}).deleted_count,
              DB.office_clients.delete_one({"client_id": cid}).deleted_count)
    sys.exit(0)

import cnis_texto  # noqa: E402
from test_iter264_cnis_texto_ficha_mista import SINT  # noqa: E402

tok = requests.post(f"{B}/api/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}).json()["session_token"]
cid = requests.post(f"{B}/api/office/clients", json={"name": "TEST_UI Ficha 264", "contact": "x", "situation": "novo"}, headers={"Authorization": f"Bearer {tok}"}).json()["client_id"]
oid = DB.office_clients.find_one({"client_id": cid})["office_id"]
did = f"ocd_TEST{uuid.uuid4().hex[:8]}"
now = datetime.now(timezone.utc)
DB.office_client_docs.insert_one({"doc_id": did, "client_id": cid, "office_id": oid, "kind": "cnis", "filename": "TEST_cnis_264.pdf", "storage_path": "x",
                                  "content_type": "application/pdf", "size": 1, "created_by": "TEST", "created_at": now, "deleted_at": None})
DB.office_client_docs.insert_one({"doc_id": did + "b", "client_id": cid, "office_id": oid, "kind": "ctps", "filename": "TEST_ctps_264.pdf", "storage_path": "x",
                                  "content_type": "application/pdf", "size": 1, "created_by": "TEST", "created_at": now, "deleted_at": None})
DB.office_client_cnis.insert_one({"client_id": cid, "office_id": oid, "doc_id": did, "leitura": cnis_texto.ler(SINT), "regularizados": [], "lido_em": now})
print(json.dumps({"token": tok, "cid": cid}))
