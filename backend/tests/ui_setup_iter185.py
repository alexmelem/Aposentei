"""Iter185 UI setup/cleanup.
setup: (a) usuário TEST_ sem CPF e sem documentos, com relatorio-caso PAGO (token em /tmp/ui185.json);
       (b) usuário TEST_ sem CPF e sem pedido (para o card CPF na hora);
       (c) conta teste@inssfacil.com com relatorio-caso PAGO (TEST_ pedido).
cleanup: apaga só o que foi criado aqui (ids/uids salvos). Uso: python ui_setup_iter185.py [setup|cleanup]"""
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import jwt
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = Path("/tmp/ui185.json")
COLS = ("servico_pedidos", "documents", "conferences", "credit_ledger", "ilim_pf_usos", "notifications", "conferencias_motor", "ai_custos", "triages", "motor_resultados")


def mk_user(tag):
    uid = f"TEST_u185{tag}_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_ UI185 {tag}", "role": "user", "perfil_inicial": "consumidor",
                         "terms_accepted_at": datetime.now(timezone.utc), "created_at": datetime.now(timezone.utc)})
    now = int(datetime.now(timezone.utc).timestamp()) - 5
    return uid, jwt.encode({"sub": uid, "iat": now, "exp": now + 7200}, os.environ["JWT_SECRET"], algorithm="HS256")


def pedido(uid, slug="relatorio-caso"):
    pid = "TEST_sp185_" + uuid.uuid4().hex[:8]
    db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": slug, "nome": "TEST_ Relatório do meu caso", "centavos": 14900, "forma": "PIX",
                                   "status": "pago", "paid_at": datetime.now(timezone.utc), "created_at": datetime.now(timezone.utc)})
    return pid


if sys.argv[1] == "setup":
    a_uid, a_tok = mk_user("a")
    b_uid, b_tok = mk_user("b")
    t = db.users.find_one({"email": "teste@inssfacil.com"}, {"_id": 0, "user_id": 1})
    ids = [pedido(a_uid), pedido(t["user_id"])]
    F.write_text(json.dumps({"a_uid": a_uid, "a_tok": a_tok, "b_uid": b_uid, "b_tok": b_tok, "ids": ids}))
    print("setup ok")
else:
    d = json.loads(F.read_text())
    print("pedidos", db.servico_pedidos.delete_many({"pedido_id": {"$in": d["ids"]}}).deleted_count)
    for uid in (d["a_uid"], d["b_uid"]):
        for c in COLS:
            db[c].delete_many({"user_id": uid})
        print("user", uid, db.users.delete_one({"user_id": uid}).deleted_count)
