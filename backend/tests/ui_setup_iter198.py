"""Iter198 UI: libera serviços (pedido isento TEST) para o cliente teste; 'down' apaga pedidos e aceites criados pelo teste."""
import json
import os
import sys
import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
UID = DB.users.find_one({"email": "teste@inssfacil.com"})["user_id"]
SLUGS = ["planejamento-empresario", "relatorio-caso-especial", "correcao-vinculos"]
F = "/tmp/iter198_ui.json"
if sys.argv[1] == "up":
    ids = []
    for s in SLUGS:
        pid = f"sp_TEST198ui_{uuid.uuid4().hex[:6]}"
        DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": UID, "slug": s, "nome": f"TEST_ {s}", "centavos": 0, "forma": "PIX", "periodicidade": None,
                                       "status": "pago", "created_at": datetime.now(timezone.utc), "isento": True})
        ids.append(pid)
    json.dump(ids, open(F, "w"))
    print("up", ids)
elif sys.argv[1] == "cnis":  # CNIS lido falso (TEST) para o essencial do relatório especial ficar enviado
    DB.documents.insert_one({"doc_id": "doc_TEST198cnis", "user_id": UID, "kind": "cnis", "filename": "TEST_cnis.pdf", "deleted_at": None,
                             "created_at": datetime.now(timezone.utc), "analysis": {"TEST": True}})
    print("cnis ok")
else:
    print("doc", DB.documents.delete_one({"doc_id": "doc_TEST198cnis"}).deleted_count)
    ids = json.load(open(F))
    print("pedidos", DB.servico_pedidos.delete_many({"pedido_id": {"$in": ids}}).deleted_count,
          "aceites", DB.docs_aceites.delete_many({"user_id": UID, "slug": {"$in": SLUGS}}).deleted_count)
