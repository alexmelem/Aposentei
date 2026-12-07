"""Iter169: helpers de banco para a suíte de Ilimitados / teste grátis / bloqueio (cria conta TEST_ direto no banco e apaga pelo id)."""
import os
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
from pymongo import MongoClient  # noqa: E402

db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def criar_usuario(nome="TEST_ Iter169"):
    from server import hash_password, make_jwt, now_utc, TERMS_VERSION
    from conftest import cpf_valido
    uid = f"user_{uuid.uuid4().hex[:12]}"
    db.users.insert_one({"user_id": uid, "email": "", "name": nome, "cpf": cpf_valido(), "picture": None, "provider": "cpf_pin",
                         "pin_hash": hash_password("4821"), "pin_set_at": now_utc(), "pin_falhas": 0, "source": "direto", "created_at": now_utc(),
                         "terms_accepted_at": now_utc(), "terms_version": TERMS_VERSION, "terms_ip": None, "last_login_at": now_utc()})
    return uid, make_jwt(uid)


def apagar(uid, office_ids):
    u = db.users.find_one({"user_id": uid}, {"_id": 0, "name": 1})
    if not (u and u.get("name", "").startswith("TEST_")):
        return
    db.users.delete_one({"user_id": uid})
    for c in ("user_sessions", "acesso_espaco_log", "assento_presenca", "office_members"):
        db[c].delete_many({"user_id": uid})
    for oid in office_ids:
        for c in ("offices", "office_members", "subscriptions", "teste_gratis", "consumos", "credit_grants", "billing_orders", "invoice_lines",
                  "cobranca_avisos", "acesso_espaco_log", "assento_presenca", "audit_log", "ai_custos", "motor_leituras"):
            db[c].delete_many({"office_id": oid})
