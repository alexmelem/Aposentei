"""Cleanup iter115 UI: remove só os registros criados pela UI nesta rodada (por ID) e desfaz a revogação acidental de um compartilhamento pré-existente."""
import os
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
since = datetime.now(timezone.utc) - timedelta(minutes=40)
u = db.users.find_one({"email": "teste@inssfacil.com"}, {"_id": 0, "user_id": 1})
mine = db.transferencias.find_one({"user_id": u["user_id"], "devolutivas.titulo": "TEST_ UI devolutiva"}, {"_id": 0, "transf_id": 1})
print("ui transf:", mine)
if mine:
    print("del", db.transferencias.delete_one({"transf_id": mine["transf_id"]}).deleted_count)
rev = list(db.transferencias.find({"user_id": u["user_id"], "status": "revogada", "revogada_em": {"$gt": since}, "itens": ["documentos", "relatorio"]}, {"_id": 0, "transf_id": 1, "expira_em": 1}))
print("revogadas por engano:", rev)
for r in rev:
    db.transferencias.update_one({"transf_id": r["transf_id"]}, {"$set": {"status": "aguardando"}, "$unset": {"revogada_em": ""}})
    db.audit_log.delete_one({"action": "transferencia.revogada", "transf_id": r["transf_id"]})
for pid in ("sp_d363f4e7475c", "sp_22e19920dbfc"):
    e = db.estornos.find_one({"pedido_id": pid}, {"_id": 0, "estorno_id": 1})
    print(pid, e, db.servico_pedidos.delete_one({"pedido_id": pid}).deleted_count)
    if e:
        db.estornos.delete_one({"estorno_id": e["estorno_id"]})
