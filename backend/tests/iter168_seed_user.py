"""Iter168: cria (ou apaga) 1 conta TEST_ sem perfil_inicial, igual à de /auth/pin/criar-conta, quando o limite por IP bloqueia a tela.
Uso: python iter168_seed_user.py criar  -> imprime user_id e token ; python iter168_seed_user.py apagar <user_id>"""
import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
from pymongo import MongoClient  # noqa: E402

db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

if sys.argv[1] == "criar":
    from server import hash_password, make_jwt, now_utc, TERMS_VERSION
    from conftest import cpf_valido
    uid = f"user_{uuid.uuid4().hex[:12]}"
    db.users.insert_one({"user_id": uid, "email": "", "name": "TEST_ Contador Iter168", "cpf": cpf_valido(), "picture": None, "provider": "cpf_pin",
                         "pin_hash": hash_password("4821"), "pin_set_at": now_utc(), "pin_falhas": 0, "source": "direto", "created_at": now_utc(),
                         "terms_accepted_at": now_utc(), "terms_version": TERMS_VERSION, "terms_ip": None, "last_login_at": now_utc()})
    print(uid, make_jwt(uid))
else:
    uid = sys.argv[2]
    u = db.users.find_one({"user_id": uid}, {"_id": 0, "perfil_inicial": 1, "name": 1})
    print("antes de apagar:", u)
    if u and u.get("name", "").startswith("TEST_"):
        print("users", db.users.delete_one({"user_id": uid}).deleted_count)
        for c in ("escritorios", "membros", "user_sessions", "carteiras", "creditos"):
            n = db[c].delete_many({"$or": [{"user_id": uid}, {"owner_id": uid}, {"dono_id": uid}]}).deleted_count
            if n:
                print(c, n)
