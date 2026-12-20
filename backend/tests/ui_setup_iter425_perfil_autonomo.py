# iter425: setup/clean for profile-autonomous spaces UI test (user with only a Jurídico office)
# python ui_setup_iter425_perfil_autonomo.py setup | clean
import os, sys, json, uuid
from datetime import datetime, timedelta, timezone
import jwt, requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
DB = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
F = "/tmp/iter425.json"


def setup():
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i425{uuid.uuid4().hex[:6]}"
    DB.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_i425 Juridico", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    h = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
    r = requests.post(f"{API}/offices", headers=h, json={"name": "TEST_i425 Escritorio Juridico", "kind": "escritorio"}, timeout=30)
    assert r.status_code in (200, 201), r.text
    oid = r.json()["office_id"]
    DB.subscriptions.update_one({"office_id": oid}, {"$set": {"ilimitado": True, "status": "ativa", "TEST_i425": True}}, upsert=True)
    json.dump({"uid": uid, "tok": tok, "oid_esc": oid}, open(F, "w"))
    print(json.dumps({"uid": uid, "oid_esc": oid}))


def clean():
    d = json.load(open(F))
    uid = d["uid"]
    oids = {d["oid_esc"]} | {o["office_id"] for o in DB.offices.find({"owner_user_id": uid}, {"office_id": 1})} | \
           {m["office_id"] for m in DB.office_members.find({"user_id": uid, "role": "proprietario"}, {"office_id": 1})}
    for o in oids:
        off = DB.offices.find_one({"office_id": o}) or {}
        if o != d["oid_esc"] and off.get("owner_user_id") not in (None, uid):
            continue
        for col in ("office_members", "office_invites", "consumos", "motor_resultados", "motor_consultas", "teste_gratis"):
            DB[col].delete_many({"office_id": o})
        DB.subscriptions.delete_many({"office_id": o})
        DB.offices.delete_one({"office_id": o})
    DB.motor_gratis.delete_many({"user_id": uid})  # iter426: chaves mg:{uid}:{kind}
    for col in ("motor_resultados", "consultas", "assento_presenca", "acesso_espaco_log", "notifications", "acomp_avisos", "user_sessions"):
        DB[col].delete_many({"user_id": uid})
    DB.users.delete_one({"user_id": uid})
    print("cleaned", uid, sorted(oids))


if __name__ == "__main__":
    {"setup": setup, "clean": clean}[sys.argv[1]]()
