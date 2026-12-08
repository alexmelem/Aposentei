import os; from dotenv import load_dotenv; load_dotenv("/app/backend/.env")
from pymongo import MongoClient
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
u = DB.users.find_one({"email": "equipe@inssfacil.com"})["user_id"]
print("lembretes admin:", list(DB.lembretes_planejamento.find({"user_id": u}, {"_id": 0, "cliente": 1, "rid": 1})))
print("motor_res admin:", DB.motor_resultados.count_documents({"user_id": u}), "| conf TEST:", DB.conferences.count_documents({"conf_id": {"$regex": "^conf_test_|^conf_TEST"}}),
      "| pedidos TEST:", DB.servico_pedidos.count_documents({"pedido_id": {"$regex": "^sp_TEST_it190"}}))
