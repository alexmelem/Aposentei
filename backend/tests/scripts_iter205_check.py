"""Iter205: inspeciona (somente leitura) o estado do cliente teste para os motores planejamento-empresario e isencao-ir-doenca-grave."""
import os
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/backend/.env")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
u = DB.users.find_one({"email": "teste@inssfacil.com"})
UID = u["user_id"]
print("user", UID, u.get("role"), u.get("perfil_inicial"))
for slug in ("planejamento-empresario", "isencao-ir-doenca-grave", "restituicao-teto", "guia-contribuicao-atraso"):
    print(slug, "pago:", DB.servico_pedidos.count_documents({"user_id": UID, "slug": slug, "status": "pago"}),
          "autos:", DB.motor_autos.count_documents({"user_id": UID, "slug": slug}),
          "resultados:", DB.motor_resultados.count_documents({"user_id": UID, "slug": slug}))
print("ilim pedidos pagos:", DB.servico_pedidos.count_documents({"user_id": UID, "slug": "ilimitado-consumidor", "status": "pago"}))
print("docs kinds:", sorted({d.get("kind") for d in DB.documents.find({"user_id": UID, "deleted_at": None}, {"kind": 1})}))
