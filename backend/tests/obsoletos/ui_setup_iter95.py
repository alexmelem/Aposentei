# Iteração 95 UI: vincula teste@inssfacil.com ao advogado lw_carlos_mendes e gera 1 declaração de residência; "clean" reverte e apaga por id.
import json, sys, requests, datetime as dt
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
B = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0].rstrip('/') + "/api"
SNAP = "/tmp/iter95_snap.json"

if sys.argv[1] == "create":
    T0 = dt.datetime.utcnow().isoformat()
    u = db.users.find_one({"email": "teste@inssfacil.com"}, {"_id": 0, "user_id": 1, "responsible_lawyer_id": 1})
    db.users.update_one({"user_id": u["user_id"]}, {"$set": {"responsible_lawyer_id": "lw_carlos_mendes"}})
    lt = requests.post(f"{B}/auth/login", json={"email": "advogado@aposentei.com", "password": "Advogado2026"}).json()["session_token"]
    p = requests.post(f"{B}/lawyer/clients/{u['user_id']}/documentos", headers={"Authorization": f"Bearer {lt}"}, json={"tipo": "declaracao_residencia"}, timeout=180).json()
    s = {"uid": u["user_id"], "orig_lawyer": u.get("responsible_lawyer_id"), "procs": [p.get("proc_id")], "t0": T0}
    json.dump(s, open(SNAP, "w"))
    print(json.dumps(s))
else:
    s = json.load(open(SNAP))
    extra = [x["proc_id"] for x in db.procuracoes.find({"user_id": s["uid"], "lawyer_id": "lw_carlos_mendes"}, {"proc_id": 1})]
    for pid in set(s["procs"] + extra):  # só existem as criadas neste teste (o cliente não tinha nenhuma antes)
        db.procuracoes.delete_one({"proc_id": pid})
    db.users.update_one({"user_id": s["uid"]}, {"$set": {"responsible_lawyer_id": s["orig_lawyer"]}})
    u = db.users.find_one({"user_id": s["uid"]}, {"_id": 0, "drive_share_failed": 1})
    f = dict(u.get("drive_share_failed") or {}); f.pop("advogado@aposentei.com", None)
    db.users.update_one({"user_id": s["uid"]}, {"$set": {"drive_share_failed": f}})
    db.notifications.delete_many({"user_id": s["uid"], "title": "Documento para assinar", "created_at": {"$gte": dt.datetime.fromisoformat(s["t0"])}})
    print("cleaned", s, extra)
