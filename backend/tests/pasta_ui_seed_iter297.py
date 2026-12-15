# UI seed for Pasta do cliente month nav/filters (iteration 297): uses iter296 seed + a DAS guide in previous month + an NFSe note; prints JSON
import asyncio
import json
import os
import subprocess
import sys
from datetime import timedelta

sys.path.insert(0, "/app/backend")
HERE = os.path.dirname(__file__)


async def extra(office_id, cid, uid):
    import server
    out = {}
    out["nota"] = await server._pasta_guardar(office_id, cid, "NFSe_TEST_002", b"%PDF-1.4 TEST nota", "application/pdf", uid)
    out["guia"] = await server._pasta_guardar(office_id, cid, "DAS_TEST_novembro", b"%PDF-1.4 TEST guia DAS", "application/pdf", uid)
    await server.db.office_client_docs.update_one({"doc_id": out["guia"]}, {"$set": {"created_at": server.now_utc() - timedelta(days=35)}})
    return out


if __name__ == "__main__":
    if sys.argv[1] == "cleanup":
        subprocess.run([sys.executable, os.path.join(HERE, "pasta_ui_seed_iter296.py"), "cleanup", *sys.argv[2:]], cwd="/app/backend")
        sys.exit(0)
    r = subprocess.run([sys.executable, os.path.join(HERE, "pasta_ui_seed_iter296.py"), "seed"], capture_output=True, text=True, cwd="/app/backend")
    base = json.loads(r.stdout.strip().splitlines()[-1])
    from dotenv import load_dotenv
    from pymongo import MongoClient
    load_dotenv('/app/backend/.env')
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    c = db.office_clients.find_one({"client_id": base["cid"]})
    import requests
    load_dotenv('/app/frontend/.env')
    uid = requests.get(f"{os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/')}/api/auth/me", headers={"Authorization": f"Bearer {base['token']}"}, timeout=30).json()["user_id"]
    base["docs"].update(asyncio.run(extra(c["office_id"], base["cid"], uid)))
    print(json.dumps(base))
