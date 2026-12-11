# Probe: usuário bloqueado consegue fazer login (recebe token)? Cria e apaga um TEST_ user.
import os
from datetime import datetime, timezone

import bcrypt
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
uid, email = "user_TEST_blklogin", "test_blklogin@exemplo.com"
db.users.delete_one({"user_id": uid})
db.users.insert_one({"user_id": uid, "email": email, "name": "TEST_BlkLogin", "role": "patient", "created_at": datetime.now(timezone.utc),
                     "password_hash": bcrypt.hashpw(b"TEST_senha123", bcrypt.gensalt()).decode(), "bloqueado": True, "bloqueado_motivo": "TEST"})
try:
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": "TEST_senha123"}, timeout=30)
    print("login bloqueado:", r.status_code, r.text[:150])
    if r.ok:
        tok = r.json()["session_token"]
        me = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        print("me:", me.status_code, me.text[:100])
finally:
    db.users.delete_one({"user_id": uid})
    db.user_sessions.delete_many({"user_id": uid})
