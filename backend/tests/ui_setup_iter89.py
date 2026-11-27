# Iteração 89: cria cliente TEST_ com pedido aberto no mural (área médica) para testar o aceite na UI do médico; "clean <uid>" remove só o que foi criado
import sys, uuid, requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
_fe = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0]
B = _fe.rstrip('/') + "/api"

if sys.argv[1] == "create":
    tag = uuid.uuid4().hex[:6]
    r = requests.post(f"{B}/auth/signup", json={"name": f"TEST89 Cliente {tag}", "email": f"test_it89ui_{tag}@example.com", "phone": "91988887777",
                                                "password": "TEST_senha89", "accept_terms": True}, timeout=30)
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    p = requests.post(f"{B}/mural", headers=h, json={"area": "medico", "text": "TEST_ preciso de laudo para auxílio por incapacidade"}).json()
    print("UID", r.json()["user"]["user_id"], "POST", p["post_id"])
else:
    uid = sys.argv[2]
    for c in ("mural_posts", "notifications", "user_sessions", "audit_log"):
        print(c, db[c].delete_many({"user_id": uid}).deleted_count)
    print("user", db.users.delete_one({"user_id": uid, "email": {"$regex": "^test_it89ui_"}}).deleted_count)
