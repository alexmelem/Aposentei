# Iteração 83: cria/remove cliente TEST_ com Plano Jurídico (advogado lw_carlos_mendes) para testar /juridico na UI
import sys, uuid, requests
from datetime import datetime, timezone
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
_fe = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0]
B = _fe.rstrip('/') + "/api"

if sys.argv[1] == "create":
    tag = uuid.uuid4().hex[:6]
    email = f"test_it83_{tag}@example.com"
    r = requests.post(f"{B}/auth/signup", json={"name": f"TEST83 Cliente {tag}", "email": email, "phone": "91988887777", "password": "TEST_senha83"}, timeout=30)
    print(r.status_code, r.text[:200])
    uid = r.json()["user"]["user_id"]
    db.users.update_one({"user_id": uid}, {"$set": {"responsible_lawyer_id": "lw_carlos_mendes"}})
    aid = f"adh_TEST83_{tag}"
    db.adhesions.insert_one({"adhesion_id": aid, "user_id": uid, "with_lawyer": True, "rescinded_at": None, "created_at": datetime.now(timezone.utc)})
    print("EMAIL", email, "UID", uid, "AID", aid)
else:
    uid, aid = sys.argv[2], sys.argv[3]
    print("adh", db.adhesions.delete_one({"adhesion_id": aid}).deleted_count)
    for c in ("legal_messages", "legal_chats", "notifications", "user_sessions"):
        print(c, db[c].delete_many({"user_id": uid}).deleted_count)
    print("user", db.users.delete_one({"user_id": uid}).deleted_count)
