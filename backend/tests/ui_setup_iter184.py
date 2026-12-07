"""Iter184 UI setup/cleanup: cliente teste com relatorio-caso PAGO (combo nas sugestões) e 2 avulsos aguardando pagamento (pagar juntos).
Uso: python ui_setup_iter184.py [setup|cleanup]"""
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = Path("/tmp/ui184.json")

if sys.argv[1] == "setup":
    u = db.users.find_one({"email": "teste@inssfacil.com"}, {"_id": 0, "user_id": 1})
    ids = []
    for slug, st, c in (("relatorio-caso", "pago", 14900), ("guia-contribuicao-atraso", "aguardando_pagamento", 4990), ("recurso-negativa", "aguardando_pagamento", 19900)):
        pid = "TEST_sp_" + uuid.uuid4().hex[:8]
        db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": u["user_id"], "slug": slug, "nome": f"TEST_{slug} — x", "centavos": c, "forma": "PIX", "periodicidade": None,
                                       "status": st, "invoice_url": "https://example.com/TEST_invoice", "created_at": datetime.now(timezone.utc)})
        ids.append(pid)
    F.write_text(json.dumps({"ids": ids}))
    print("setup", ids)
else:
    d = json.loads(F.read_text())
    print("cleanup", db.servico_pedidos.delete_many({"pedido_id": {"$in": d["ids"]}}).deleted_count)
