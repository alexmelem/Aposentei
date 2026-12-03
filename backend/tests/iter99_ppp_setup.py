# Iteration 99: insere/remove um PPP liberado de teste (com advogado, como o release atual grava) p/ checar textos do cliente e PDF. Uso: setup|cleanup
import sys
from datetime import datetime, timezone
from pathlib import Path
from pymongo import MongoClient


def _env(key):
    for line in Path("/app/backend/.env").read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')


db = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]
PID = "ppp_TEST_iter99"
uid = db.users.find_one({"email": "teste@inssfacil.com"})["user_id"]
if sys.argv[1] == "setup":
    db.ppp_analyses.delete_many({"ppp_id": PID})
    now = datetime.now(timezone.utc)
    db.ppp_analyses.insert_one({"ppp_id": PID, "user_id": uid, "status": "liberado", "value": 300, "files": ["TEST_ppp.pdf"], "doc_ids": [],
                                "created_at": now, "paid_at": now, "released_at": now, "released_by": "equipe@inssfacil.com",
                                "parecer": "TEST_ Parecer de teste do PPP. Ruído acima de 85 dB entre 1996 e 2004, período pode ser especial.\n\nEsta é uma análise prévia.",
                                "lawyer_id": "lw_carlos_mendes", "lawyer_name": "Dr. Carlos Mendes", "lawyer_oab": "OAB/SP 123456"})
    print("setup ok")
else:
    print("removed", db.ppp_analyses.delete_many({"ppp_id": PID}).deleted_count)
