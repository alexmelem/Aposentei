"""Iter201 UI: libera planejamento-empresario e guia-contribuicao-atraso (pedido isento TEST) para o cliente teste; 'down' apaga pedido, aceites,
pedidos_orgao e motor_resultados criados depois do 'up'."""
import json
import os
import sys
import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
UID = DB.users.find_one({"email": "teste@inssfacil.com"})["user_id"]
SLUGS = ["planejamento-empresario", "guia-contribuicao-atraso"]
F = "/tmp/iter201_ui.json"
if sys.argv[1] == "up":
    t0 = datetime.now(timezone.utc)
    pids = []
    for SLUG in SLUGS:
        pid = f"sp_TEST201ui_{uuid.uuid4().hex[:6]}"
        DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": UID, "slug": SLUG, "nome": f"TEST_ {SLUG}", "centavos": 0, "forma": "PIX", "periodicidade": None,
                                       "status": "pago", "created_at": t0, "isento": True})
        pids.append(pid)
    json.dump({"pids": pids, "t0": t0.isoformat()}, open(F, "w"))
    print("up", pids)
else:
    st = json.load(open(F))
    t0 = datetime.fromisoformat(st["t0"])
    po = [d["pid"] for d in DB.pedidos_orgao.find({"user_id": UID, "at": {"$gte": t0}}, {"pid": 1})]
    rids = [d["rid"] for d in DB.motor_resultados.find({"user_id": UID, "em": {"$gte": t0}}, {"rid": 1}) if d.get("rid")]
    print("pedidos", DB.servico_pedidos.delete_many({"pedido_id": {"$in": st["pids"]}}).deleted_count,
          "aceites", DB.docs_aceites.delete_many({"user_id": UID, "slug": {"$in": SLUGS}, "at": {"$gte": t0}}).deleted_count,
          "pedidos_orgao", DB.pedidos_orgao.delete_many({"pid": {"$in": po}}).deleted_count,
          "resultados", DB.motor_resultados.delete_many({"rid": {"$in": rids}}).deleted_count,
          "lembretes", DB.lembretes_planejamento.delete_many({"rid": {"$in": rids}}).deleted_count,
          "motor_autos", DB.motor_autos.delete_many({"user_id": UID, "slug": {"$in": SLUGS}, "em": {"$gte": t0}}).deleted_count)
