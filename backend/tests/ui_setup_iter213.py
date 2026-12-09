"""Iter213 UI: cria usuário TEST_ sem assinatura e com desconto_retorno válido (10%) e grava o token em /tmp/iter213_ui.json; 'down' apaga por user_id."""
import json, os, sys, uuid
from datetime import datetime, timedelta, timezone
import jwt
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/backend/.env")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/iter213_ui.json"
if sys.argv[1] == "up":
    uid = f"TEST_u213ui_{uuid.uuid4().hex[:6]}"; t0 = datetime.now(timezone.utc)
    DB.users.insert_one({"user_id": uid, "name": "TEST_ Volta Silva", "email": f"{uid.lower()}@example.org", "role": "cliente", "created_at": t0,
                         "desconto_retorno": {"pct": 10, "ate": t0 + timedelta(days=30), "usado_em": None}})
    tok = jwt.encode({"sub": uid, "iat": int(t0.timestamp()), "exp": int((t0 + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    json.dump({"uid": uid, "tok": tok}, open(F, "w")); print("up", uid)
else:
    uid = json.load(open(F))["uid"]
    print("users", DB.users.delete_many({"user_id": uid}).deleted_count, "pedidos", DB.servico_pedidos.delete_many({"user_id": uid}).deleted_count,
          "notif", DB.notifications.delete_many({"user_id": uid}).deleted_count, "audit", DB.audit_log.delete_many({"user_id": uid}).deleted_count)
