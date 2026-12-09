# Iter222 UI setup: cria cliente TEST_ no escritório de teste e grava PDF de CNIS falso + PNG em /tmp. Uso: python ui_setup_iter222_ficha.py [cleanup <cid>]
import json, os, sys
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, "/app/backend/tests")
load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
B = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

if len(sys.argv) > 2 and sys.argv[1] == "cleanup":
    cid = sys.argv[2]
    print(DB.office_client_docs.delete_many({"client_id": cid}).deleted_count, DB.office_client_cnis.delete_many({"client_id": cid}).deleted_count,
          DB.office_clients.delete_one({"client_id": cid}).deleted_count)
    sys.exit(0)

from test_iter222_ficha_cliente import _cnis_pdf, PNG  # noqa: E402
open("/tmp/TEST_cnis_iter222.pdf", "wb").write(_cnis_pdf())
open("/tmp/TEST_rg_iter222.png", "wb").write(PNG)
tok = requests.post(f"{B}/api/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}).json()["session_token"]
cid = requests.post(f"{B}/api/office/clients", json={"name": "TEST_UI Ficha 222", "contact": "x", "situation": "novo"}, headers={"Authorization": f"Bearer {tok}"}).json()["client_id"]
print(json.dumps({"token": tok, "cid": cid}))
