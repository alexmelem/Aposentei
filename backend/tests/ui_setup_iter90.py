# Iteração 90: prepara teste@ para a conferência na UI (1 crédito + CNIS TEST_) e um cliente TEST_ com pedido médico aceito pelo médico.
# "create" grava um snapshot em /tmp/iter90_snap.json; "clean" restaura créditos/triagem do teste@ e remove só o que foi criado (por id).
import json, sys, uuid, requests
from datetime import datetime, timezone
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
B = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0].rstrip('/') + "/api"
SNAP = "/tmp/iter90_snap.json"

if sys.argv[1] == "create":
    u = db.users.find_one({"email": "teste@inssfacil.com"})
    tri = db.triages.find_one({"user_id": u["user_id"]}, sort=[("created_at", -1)])
    snap = {"uid": u["user_id"], "ai_credits": u.get("ai_credits"), "triage_id": tri and tri["triage_id"], "ai_result": tri and tri.get("ai_result"),
            "confs_before": [c["conf_id"] for c in db.conferences.find({"user_id": u["user_id"]})],
            "ledger_before": [c["entry_id"] for c in db.credit_ledger.find({"user_id": u["user_id"]})],
            "notif_before": [str(n["_id"]) for n in db.notifications.find({"user_id": u["user_id"]}, {"_id": 1})]}
    has_cnis = db.documents.find_one({"user_id": u["user_id"], "kind": "cnis", "deleted_at": None, "analysis": {"$nin": [None, ""]}})
    snap["doc_id"] = None
    if not has_cnis:
        snap["doc_id"] = f"doc_test90ui_{uuid.uuid4().hex[:6]}"
        db.documents.insert_one({"doc_id": snap["doc_id"], "user_id": u["user_id"], "kind": "cnis", "filename": "TEST_cnis.pdf", "deleted_at": None,
                                 "analysis": "CNIS: Vínculo Empresa ABC 01/03/1995 a 12/2005 indicador PEXT; Loja Y 02/2006-12/2015 completas.", "created_at": datetime.now(timezone.utc)})
    db.users.update_one({"user_id": u["user_id"]}, {"$set": {"ai_credits": 1}})
    tag = uuid.uuid4().hex[:6]
    r = requests.post(f"{B}/auth/signup", json={"name": f"TEST90 Paciente {tag}", "email": f"test_iter90ui_{tag}@example.com", "phone": "91988887777",
                                                "password": "TEST_senha90", "accept_terms": True}, timeout=30)
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    p = requests.post(f"{B}/mural", headers=h, json={"area": "medico", "text": "TEST_ preciso de laudo para auxílio iter90"}).json()
    dh = {"Authorization": "Bearer " + requests.post(f"{B}/auth/login", json={"email": "medico@aposentei.com", "password": "Medico2026"}).json()["session_token"]}
    print("accept", requests.post(f"{B}/pro/mural/{p['post_id']}/accept", headers=dh).status_code)
    snap["test_uid"], snap["post_id"] = r.json()["user"]["user_id"], p["post_id"]
    json.dump(snap, open(SNAP, "w"), default=str)
    print(json.dumps({k: snap[k] for k in ("uid", "ai_credits", "triage_id", "doc_id", "test_uid", "post_id")}, default=str), "has_cnis_before", bool(has_cnis))
else:
    s = json.load(open(SNAP))
    uid = s["uid"]
    db.users.update_one({"user_id": uid}, {"$set": {"ai_credits": s["ai_credits"]}} if s["ai_credits"] is not None else {"$unset": {"ai_credits": ""}})
    if s["triage_id"] and s["ai_result"] is not None:
        tri = db.triages.find_one({"triage_id": s["triage_id"]})
        ar = s["ai_result"]
        db.triages.update_one({"triage_id": s["triage_id"]}, {"$set": {"ai_result": ar}})
    if s["doc_id"]:
        print("doc", db.documents.delete_one({"doc_id": s["doc_id"]}).deleted_count)
    new_confs = [c["conf_id"] for c in db.conferences.find({"user_id": uid}) if c["conf_id"] not in s["confs_before"]]
    print("confs", new_confs, db.conferences.delete_many({"conf_id": {"$in": new_confs}}).deleted_count)
    new_led = [c["entry_id"] for c in db.credit_ledger.find({"user_id": uid}) if c["entry_id"] not in s["ledger_before"]]
    print("ledger", db.credit_ledger.delete_many({"entry_id": {"$in": new_led}}).deleted_count)
    from bson import ObjectId
    new_n = [n["_id"] for n in db.notifications.find({"user_id": uid}, {"_id": 1}) if str(n["_id"]) not in s["notif_before"]]
    print("notifs", db.notifications.delete_many({"_id": {"$in": new_n}}).deleted_count)
    t = s["test_uid"]
    for c in ("mural_posts", "notifications", "user_sessions", "audit_log"):
        print(c, db[c].delete_many({"user_id": t}).deleted_count)
    print("user", db.users.delete_one({"user_id": t, "email": {"$regex": "^test_iter90ui_"}}).deleted_count)
