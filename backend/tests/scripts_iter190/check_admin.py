import os; from dotenv import load_dotenv; load_dotenv("/app/backend/.env")
from pymongo import MongoClient
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
u = DB.users.find_one({"email": "equipe@inssfacil.com"}, {"_id": 0, "user_id": 1, "role": 1})
print(u)
for c in ("revisoes_consumidor", "pagamentos_consumidor"):
    print(c, DB[c].count_documents({"user_id": u["user_id"]}))
print("motor_res", DB.motor_resultados.count_documents({"user_id": u["user_id"], "slug": "isencao-ir-doenca-grave", "office_id": None}))
print("conf admin", DB.conferences.count_documents({"user_id": u["user_id"]}))
