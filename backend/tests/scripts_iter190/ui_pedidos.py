"""Iter190 UI: pedidos isentos TEST_ (só no banco, sem cobrança) para o admin; 'clean' apaga por pedido_id."""
import os, sys
from datetime import datetime, timezone
from dotenv import load_dotenv; load_dotenv("/app/backend/.env")
from pymongo import MongoClient
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
UID = DB.users.find_one({"email": "equipe@inssfacil.com"})["user_id"]
IDS = [f"sp_TEST_it190_{s}" for s in ("isencao-ir-doenca-grave", "revisao-beneficio", "pagamento-nao-recebido")]
if sys.argv[1] == "seed":
    for pid in IDS:
        slug = pid.replace("sp_TEST_it190_", "")
        DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": UID, "slug": slug, "nome": "TEST", "centavos": 0, "forma": "PIX", "status": "pago", "isento": True,
                                       "created_at": datetime.now(timezone.utc), "paid_at": datetime.now(timezone.utc)})
    print("ok")
else:
    print(DB.servico_pedidos.delete_many({"pedido_id": {"$in": IDS}}).deleted_count)
