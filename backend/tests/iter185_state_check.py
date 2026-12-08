"""Iter185 leitura (somente leitura) do estado da conta teste: pedidos, créditos, documentos CNIS/PPP, usos da assinatura."""
import os
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
u = db.users.find_one({"email": "teste@inssfacil.com"}, {"_id": 0, "user_id": 1, "ai_credits": 1, "cpf": 1, "role": 1, "real_role": 1})
print("user", u)
uid = u["user_id"]
for p in db.servico_pedidos.find({"user_id": uid}, {"_id": 0, "pedido_id": 1, "slug": 1, "status": 1, "conferencias_usadas": 1, "encerrado_cobranca": 1}):
    print("pedido", p)
for d in db.documents.find({"user_id": uid, "deleted_at": None}, {"_id": 0, "doc_id": 1, "kind": 1, "problema": 1, "analysis": 1}):
    print("doc", d.get("doc_id"), d.get("kind"), d.get("problema"), bool(d.get("analysis")))
print("ilim usos", list(db.ilim_pf_usos.find({"user_id": uid}, {"_id": 0})))
print("confs", db.conferences.count_documents({"user_id": uid}))
