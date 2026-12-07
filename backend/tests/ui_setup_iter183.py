"""Iter183 UI setup/cleanup: resultado TEST_ de relatorio-caso para o cliente teste e remoção dos pedidos criados no teste.
Uso: python ui_setup_iter183.py [setup|cleanup|fake_pedido SLUG]"""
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
F = Path("/tmp/ui183.json")

if sys.argv[1] == "setup":
    u = db.users.find_one({"email": "teste@inssfacil.com"}, {"_id": 0, "user_id": 1})
    rid = "TEST_" + uuid.uuid4().hex[:10]
    antes = [p["pedido_id"] for p in db.servico_pedidos.find({"user_id": u["user_id"]}, {"pedido_id": 1})]
    db.motor_resultados.insert_one({"rid": rid, "user_id": u["user_id"], "office_id": None, "case_id": None, "slug": "relatorio-caso", "dados": {},
                                    "resultado": {"resumo": [{"rotulo": "TEST_tempo", "valor": "30 anos"}], "achados": [], "roteiro": []},
                                    "em": datetime.now(timezone.utc)})
    F.write_text(json.dumps({"rid": rid, "uid": u["user_id"], "antes": antes}))
    print("setup", rid, "pedidos antes", len(antes))
elif sys.argv[1] == "fake_pedido":
    d = json.loads(F.read_text())
    pid = "sp_TEST_" + uuid.uuid4().hex[:8]
    db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": d["uid"], "slug": sys.argv[2], "nome": "TEST_", "centavos": 100, "forma": "PIX", "periodicidade": None,
                                   "status": "aguardando_pagamento", "invoice_url": "https://example.com/TEST_invoice", "created_at": datetime.now(timezone.utc)})
    print("fake", pid)
else:
    d = json.loads(F.read_text())
    a = db.motor_resultados.delete_one({"rid": d["rid"]}).deleted_count
    novos = [p["pedido_id"] for p in db.servico_pedidos.find({"user_id": d["uid"]}, {"pedido_id": 1}) if p["pedido_id"] not in d["antes"]]
    b = db.servico_pedidos.delete_many({"pedido_id": {"$in": novos}}).deleted_count if novos else 0
    print("cleanup ok", a, b, novos)
