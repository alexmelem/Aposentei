# Iter331: reaproveita setup_iter327 e cria também espaço kind empresa (com cliente/caso); modos: setup | clean
import json
import os
import subprocess
import sys

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = "/tmp/ui_iter327.json"
S327 = "/app/test_reports/scripts_iter327/setup_iter327.py"
sys.path.insert(0, "/app/test_reports/scripts_iter327")

if sys.argv[1] == "setup":
    subprocess.run([sys.executable, S327, "setup"], check=True)
    d = json.load(open(ST))
    import importlib.util
    spec = importlib.util.spec_from_file_location("s327", S327)
    # mk_user sem executar o main do script: copia mínima
    from datetime import datetime, timedelta, timezone
    import uuid
    import jwt
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i331emp{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_UI emp", "role": "patient", "created_at": now,
                         "perfil_inicial": "empresa", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    h = {"Authorization": f"Bearer {tok}"}
    r = requests.post(f"{API}/offices", headers=h, json={"name": "TEST_UI emp", "kind": "empresa"}, timeout=30)
    print("create empresa", r.status_code, r.text[:200])
    oid = r.json()["office_id"]
    h["X-Office-Id"] = oid
    cli = requests.post(f"{API}/office/clients", headers=h, json={"name": "TEST_Cliente Ana", "contact": "ana@exemplo.com"}, timeout=30).json().get("client_id")
    cs = requests.post(f"{API}/office/cases", headers=h, json={"title": "TEST_Caso Ana", "client_id": cli}, timeout=30).json()["case_id"]
    d["emp"] = {"user_id": uid, "token": tok, "office_id": oid, "client_id": cli, "case_id": cs}
    json.dump(d, open(ST, "w"))
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "token"} for k, v in d.items()}, indent=1))
else:
    d = json.load(open(ST))
    e = d.pop("emp", None)
    if e:
        oid = e["office_id"]
        for c in ("office_client_docs", "office_client_cnis", "office_cases", "office_clients", "office_members", "case_events", "assento_presenca", "acesso_espaco_log",
                  "office_crm_fechamentos", "casos_periodos", "casos_salarios", "casos_trilhas", "bpc_casos", "planejamentos"):
            db[c].delete_many({"office_id": oid})
        db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_UI"}})
        db.user_sessions.delete_many({"user_id": e["user_id"]})
        db.users.delete_one({"user_id": e["user_id"], "name": {"$regex": "^TEST_UI"}})
    for k in ("esc", "cont"):  # BPC/Planejamento gravados nos casos TEST_ (iter330/331)
        for c in ("casos_bpc", "casos_planejamento"):
            print(c, db[c].delete_many({"chave": f"o:{d[k]['office_id']}", "caso_id": d[k]["case_id"]}).deleted_count)
    json.dump(d, open(ST, "w"))
    subprocess.run([sys.executable, S327, "clean"], check=True)
