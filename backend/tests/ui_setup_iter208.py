"""Iter208 UI: grava assinatura Básico paga de teste (isenta) para o cliente teste; 'down' apaga o pedido e os usos criados depois do 'up'."""
import json, os, sys, uuid
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/backend/.env")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
UID = DB.users.find_one({"email": "teste@inssfacil.com"})["user_id"]
F = "/tmp/iter208_ui.json"
if sys.argv[1] == "up":
    t0 = datetime.now(timezone.utc); pid = f"sp_TEST208ui_{uuid.uuid4().hex[:6]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": UID, "slug": "ilimitado-consumidor", "plano": "ilim_consumidor", "nome": "TEST_ Básico (mensal)", "centavos": 4990,
                                   "periodicidade": "mensal", "status": "pago", "isento": True, "paid_at": t0, "pago_ate": t0 + timedelta(days=20), "created_at": t0})
    json.dump({"pid": pid, "t0": t0.isoformat()}, open(F, "w")); print("up", pid)
else:
    st = json.load(open(F)); t0 = datetime.fromisoformat(st["t0"])
    print("pedido", DB.servico_pedidos.delete_one({"pedido_id": st["pid"]}).deleted_count,
          "usos", DB.ilim_pf_usos.delete_many({"user_id": UID, "at": {"$gte": t0}}).deleted_count,
          "avisos", DB.pf_avisos_creditos.delete_many({"user_id": UID, "em": {"$gte": t0}}).deleted_count,
          "notif", DB.notifications.delete_many({"user_id": UID, "created_at": {"$gte": t0}, "title": "Seus créditos estão acabando"}).deleted_count)
