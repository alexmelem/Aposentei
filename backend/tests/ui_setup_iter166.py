"""Iter166 UI: ocupa os 2 usuários do escritório de teste com 2 membros TEST_ (AS-01 para o dono) e limpa depois.
Uso: python ui_setup_iter166.py ocupar|liberar|um|limpar"""
import os
import sys
from datetime import datetime, timezone

from pymongo import MongoClient

DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
OID = "of_a9afc3c07a08"
DONO = "user_b97dfe64915f"
TU = ["user_test166ui_a", "user_test166ui_b"]
now = datetime.now(timezone.utc)
cmd = sys.argv[1]
if cmd == "ocupar":
    for u in TU:
        DB.users.update_one({"user_id": u}, {"$setOnInsert": {"user_id": u, "email": f"{u}@example.com", "name": f"TEST It166 {u[-1].upper()}", "role": "user", "created_at": now}}, upsert=True)
        DB.office_members.update_one({"office_id": OID, "user_id": u}, {"$setOnInsert": {"office_id": OID, "user_id": u, "email": f"{u}@example.com", "role": "advogado", "status": "ativo", "created_at": now}}, upsert=True)
        DB.assento_presenca.update_one({"office_id": OID, "user_id": u}, {"$set": {"ultimo_uso": now, "desde": now, "email": f"{u}@example.com", "nome": f"TEST It166 {u[-1].upper()}"}}, upsert=True)
    DB.assento_presenca.delete_many({"office_id": OID, "user_id": DONO})
elif cmd == "liberar":
    DB.assento_presenca.delete_many({"office_id": OID, "user_id": {"$in": TU}})
elif cmd == "um":
    DB.assento_presenca.update_one({"office_id": OID, "user_id": TU[0]}, {"$set": {"ultimo_uso": now, "desde": now, "email": f"{TU[0]}@example.com", "nome": "TEST It166 A"}}, upsert=True)
elif cmd == "limpar":
    DB.assento_presenca.delete_many({"office_id": OID})
    DB.office_members.delete_many({"office_id": OID, "user_id": {"$in": TU}})
    DB.audit_log.delete_many({"office_id": OID, "user_id": {"$in": TU}, "action": "assento_liberado"})
    DB.users.delete_many({"user_id": {"$in": TU}})
print(cmd, "presenca:", [(x["user_id"], x.get("nome")) for x in DB.assento_presenca.find({"office_id": OID}, {"_id": 0})])
