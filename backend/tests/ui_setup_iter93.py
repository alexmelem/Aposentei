# Iteração 92: prepara cliente TEST_ (ack, consentimento, advogado responsável, CPF, procuração) e tokens para UI. "clean" remove por id.
import json, sys, uuid, datetime as dt, requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
B = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0].rstrip('/') + "/api"
SNAP = "/tmp/iter93_snap.json"

if sys.argv[1] == "create":
    tag = uuid.uuid4().hex[:6]
    r = requests.post(f"{B}/auth/signup", json={"name": f"TEST93 Cliente {tag}", "email": f"test_iter93_{tag}@example.com", "phone": "91988880000", "password": "TEST_senha93", "accept_terms": True}, timeout=30)
    uid, tok = r.json()["user"]["user_id"], r.json()["session_token"]
    now = dt.datetime.now(dt.timezone.utc)
    db.users.update_one({"user_id": uid}, {"$set": {"private_app_ack_at": now, "cpf": "52998224725", "responsible_lawyer_id": "lw_carlos_mendes", "responsible_lawyer_name": "Carlos Mendes", "lawyer_source": "mural"}})
    db.consents.insert_one({"user_id": uid, "kind": "usuario_profissional", "version": "2026-11-v7", "at": now})
    lt = requests.post(f"{B}/auth/login", json={"email": "advogado@aposentei.com", "password": "Advogado2026"}).json()["session_token"]
    p = requests.post(f"{B}/lawyer/clients/{uid}/procuracao", headers={"Authorization": f"Bearer {lt}"}, timeout=60).json()
    json.dump({"uid": uid, "tok": tok, "lawyer_tok": lt, "proc": p.get("proc_id")}, open(SNAP, "w"))
    print(json.dumps({"uid": uid, "tok": tok, "lawyer_tok": lt, "proc": p.get("proc_id")}))
else:
    s = json.load(open(SNAP))
    for col in ("consents", "notifications", "procuracoes", "protocolo_service", "mural_posts", "support_messages", "user_sessions", "legal_messages"):
        db[col].delete_many({"user_id": s["uid"]})
    db.users.delete_one({"user_id": s["uid"]})
    ids = [x["session_id"] for x in db.pro_sessions.find({"client_name": {"$regex": "^TEST UI"}, "pro_id": "lw_carlos_mendes"}, {"session_id": 1})]
    for sid in ids:
        db.pro_sessions.delete_one({"session_id": sid}); db.ledger_uc.delete_many({"sessao_id": sid}); db.pro_payouts.delete_many({"session_id": sid})
    print("cleaned", s["uid"], ids)
