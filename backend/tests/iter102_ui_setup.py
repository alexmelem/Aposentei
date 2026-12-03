# Iteration 102 UI setup: user (cria TEST user) | version <email> <case_id> | tamper <case_id> | cleanup <email>
import sys
from pathlib import Path

import requests
from pymongo import MongoClient


def _env(path, key):
    for line in Path(path).read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')


db = MongoClient(_env("/app/backend/.env", "MONGO_URL"))[_env("/app/backend/.env", "DB_NAME")]
B = _env("/app/frontend/.env", "EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
EMAIL, PWD = "test_it102_ui@example.org", "Senha12345!"


def _login():
    return {"Authorization": f"Bearer {requests.post(f'{B}/auth/login', json={'email': EMAIL, 'password': PWD}).json()['session_token']}"}


cmd = sys.argv[1]
if cmd == "user":
    r = requests.post(f"{B}/auth/signup", json={"email": EMAIL, "password": PWD, "name": "TEST It102 UI", "phone": "11987654321", "accept_terms": True})
    print(r.status_code, r.text[:120])
elif cmd == "version":
    cid = sys.argv[2]
    h = _login()
    oid = db.office_cases.find_one({"case_id": cid})["office_id"]
    r = requests.post(f"{B}/office/cases/{cid}/versions", json={"artifact_type": "calculo", "content": {"rmi": "1518.00"}, "memory": {"regra": "media"}, "norm_version": "2026-12"},
                      headers={**h, "X-Office-Id": oid})
    print(r.status_code, r.text)
elif cmd == "cases":
    u = db.users.find_one({"email": EMAIL})
    for m in db.office_members.find({"user_id": u["user_id"]}):
        print([c["case_id"] for c in db.office_cases.find({"office_id": m["office_id"]})], m["office_id"])
elif cmd == "tamper":
    r = db.artifact_versions.update_one({"case_id": sys.argv[2], "version": 1}, {"$set": {"content.rmi": "9999.00"}})
    print("tampered", r.modified_count)
elif cmd == "cleanup":
    u = db.users.find_one({"email": EMAIL})
    if u:
        oids = [m["office_id"] for m in db.office_members.find({"user_id": u["user_id"]})]
        cids = [c["case_id"] for c in db.office_cases.find({"office_id": {"$in": oids}})]
        for c in ("artifact_versions", "case_events", "office_cases", "office_members", "read_log", "office_clients", "offices"):
            db[c].delete_many({"office_id": {"$in": oids}})
        for cid in cids:
            db.counters.delete_many({"_id": {"$regex": f"^(v|ev):{cid}"}})
        db.user_sessions.delete_many({"user_id": u["user_id"]})
        db.users.delete_one({"user_id": u["user_id"]})
    print("cleanup ok")
