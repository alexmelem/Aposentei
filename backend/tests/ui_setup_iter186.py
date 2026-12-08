"""Iter186 UI setup/cleanup.
setup: (a) usuário TEST_ com relatorio-caso PAGO e um CNIS SEM leitura (analysis None) — página do serviço/conferência;
       (b) usuário TEST_ sem CPF e sem pedido (CpfNaHora dígito verificador).
cleanup: apaga só o que foi criado aqui. Uso: python ui_setup_iter186.py [setup|cleanup]"""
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
F = Path("/tmp/ui186.json")
COLS = ("servico_pedidos", "documents", "conferences", "credit_ledger", "ilim_pf_usos", "notifications", "conferencias_motor", "ai_custos", "triages", "motor_resultados")


def mk_user(tag):
    uid = f"TEST_u186{tag}_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_ UI186 {tag}", "role": "user", "perfil_inicial": "consumidor",
                         "phone": "11999998888", "terms_accepted_at": datetime.now(timezone.utc), "created_at": datetime.now(timezone.utc)})
    now = int(datetime.now(timezone.utc).timestamp()) - 5
    return uid, jwt.encode({"sub": uid, "iat": now, "exp": now + 7200}, os.environ["JWT_SECRET"], algorithm="HS256")


if sys.argv[1] == "setup":
    a_uid, a_tok = mk_user("a")
    b_uid, b_tok = mk_user("b")
    db.servico_pedidos.insert_one({"pedido_id": "TEST_sp186_" + uuid.uuid4().hex[:8], "user_id": a_uid, "slug": "relatorio-caso", "nome": "TEST_ Relatório", "centavos": 2100,
                                   "forma": "PIX", "status": "pago", "paid_at": datetime.now(timezone.utc), "created_at": datetime.now(timezone.utc)})
    db.documents.insert_one({"doc_id": "TEST_doc186_" + uuid.uuid4().hex[:6], "user_id": a_uid, "kind": "cnis", "filename": "TEST_cnis.pdf", "deleted_at": None,
                             "analysis": None, "created_at": datetime.now(timezone.utc)})
    F.write_text(json.dumps({"a_uid": a_uid, "a_tok": a_tok, "b_uid": b_uid, "b_tok": b_tok}))
    print(json.dumps({"a_uid": a_uid, "a_tok": a_tok, "b_uid": b_uid, "b_tok": b_tok}))
else:
    d = json.loads(F.read_text())
    for uid in (d["a_uid"], d["b_uid"]):
        for c in COLS:
            db[c].delete_many({"user_id": uid})
        print("user", uid, db.users.delete_one({"user_id": uid}).deleted_count)
