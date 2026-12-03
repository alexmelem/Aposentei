# Iteration 99 UI: insere/remove cnis_support pago (sem autorização) para o cliente teste. Uso: python iter99_ui_setup.py setup|cleanup
import sys
from datetime import datetime, timezone
from pathlib import Path
from pymongo import MongoClient


def _env(key):
    for line in Path("/app/backend/.env").read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')


db = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]
PAY = "pay_TEST_ui99"
uid = db.users.find_one({"email": "teste@inssfacil.com"})["user_id"]
if sys.argv[1] == "setup":
    db.cnis_support.delete_many({"asaas_payment_id": PAY})
    now = datetime.now(timezone.utc)
    db.cnis_support.insert_one({"user_id": uid, "asaas_payment_id": PAY, "value": 100, "status": "pago", "created_at": now, "paid_at": now})
    print("setup ok", uid)
else:
    print("removed", db.cnis_support.delete_many({"asaas_payment_id": PAY}).deleted_count)
