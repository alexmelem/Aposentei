# Iteration 100 UI setup: procs (procuração/contrato/declaração pendentes p/ cliente teste) | link (advogado direto lw_carlos_mendes) | cleanup
import sys
from datetime import datetime, timezone
from pathlib import Path
from pymongo import MongoClient


def _env(key):
    for line in Path("/app/backend/.env").read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')


db = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]
uid = db.users.find_one({"email": "teste@inssfacil.com"})["user_id"]
IDS = {"prc_TEST_ui100a": ("procuracao", "Procuração"), "prc_TEST_ui100b": ("contrato_honorarios", "Contrato de Prestação de Serviços Advocatícios e Honorários"),
       "prc_TEST_ui100c": ("declaracao_residencia", "Declaração de residência")}
cmd = sys.argv[1]
if cmd == "procs":
    for pid, (t, label) in IDS.items():
        db.procuracoes.delete_one({"proc_id": pid})
        db.procuracoes.insert_one({"proc_id": pid, "tipo": t, "tipo_label": label, "user_id": uid, "lawyer_id": "lw_carlos_mendes", "lawyer_name": "Dr. Carlos Mendes",
                                   "path": "TEST/none.pdf", "status": "aguardando_assinatura", "created_at": datetime.now(timezone.utc)})
    print("procs ok")
elif cmd == "link":
    db.users.update_one({"user_id": uid}, {"$set": {"responsible_lawyer_id": "lw_carlos_mendes", "lawyer_source": "direto"}})
    print("link ok")
elif cmd == "unlink":
    db.users.update_one({"user_id": uid}, {"$set": {"responsible_lawyer_id": None}, "$unset": {"lawyer_source": ""}})
    print("unlink ok")
else:
    for pid in IDS:
        db.procuracoes.delete_one({"proc_id": pid})
    db.users.update_one({"user_id": uid}, {"$set": {"responsible_lawyer_id": None}, "$unset": {"lawyer_source": ""}})
    print("cleanup ok")
