# UI seed for Compartilhar redesign (iteration 296): creates a TEST client with email + fiscal docs; prints JSON with token/cid
import json
import os
import subprocess
import sys

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
SEED = os.path.join(os.path.dirname(__file__), "pasta_seed_iter295.py")

if __name__ == "__main__":
    if sys.argv[1] == "cleanup":
        subprocess.run([sys.executable, SEED, "cleanup", *sys.argv[2:]], cwd="/app/backend")
        sys.exit(0)
    t = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30).json()["session_token"]
    h = {"Authorization": f"Bearer {t}"}
    uid = requests.get(f"{BASE_URL}/api/auth/me", headers=h, timeout=30).json()["user_id"]
    cid = requests.post(f"{BASE_URL}/api/office/clients", headers=h, json={"name": "TEST_PastaUI296"}, timeout=30).json()["client_id"]
    load_dotenv('/app/backend/.env')
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    office_id = db.office_clients.find_one({"client_id": cid})["office_id"]
    r = subprocess.run([sys.executable, SEED, "seed", office_id, cid, uid, "delivered@resend.dev"], capture_output=True, text=True, cwd="/app/backend")
    docs = json.loads(r.stdout.strip().splitlines()[-1])
    print(json.dumps({"token": t, "cid": cid, "docs": docs}))
