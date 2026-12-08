"""Iter192 UI: pedido pago TEST_ (só no banco, sem cobrança) do planejamento-empresario para o admin equipe. seed|clean (apaga por id)."""
import os, sys
from datetime import datetime, timezone
from dotenv import load_dotenv; load_dotenv("/app/backend/.env")
from pymongo import MongoClient
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
UID = DB.users.find_one({"email": "equipe@inssfacil.com"})["user_id"]
PID = "sp_TEST_it192_planejamento"
if sys.argv[1] == "seed":
    now = datetime.now(timezone.utc)
    DB.servico_pedidos.update_one({"pedido_id": PID}, {"$setOnInsert": {"pedido_id": PID, "user_id": UID, "slug": "planejamento-empresario", "nome": "TEST", "centavos": 0, "forma": "PIX",
                                  "status": "pago", "isento": True, "created_at": now, "paid_at": now}}, upsert=True)
    print("seeded", PID)
else:
    print(DB.servico_pedidos.delete_one({"pedido_id": PID}).deleted_count)
    rids = [d["rid"] for d in DB.motor_resultados.find({"user_id": UID, "slug": "planejamento-empresario", "office_id": None, "dados.cliente": "TEST_ UI 192"}, {"rid": 1})]
    print("rids", len(rids), DB.motor_resultados.delete_many({"rid": {"$in": rids}}).deleted_count)
    print("lembretes", DB.lembretes_planejamento.delete_many({"user_id": UID, "office_id": None, "cliente": "TEST_ UI 192"}).deleted_count)
