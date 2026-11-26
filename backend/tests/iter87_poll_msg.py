# Iter87: insere/remove (por msg_id) uma mensagem TEST_ no chat médico de teste para conferir que o polling traz mensagens novas
import os, sys
from datetime import datetime, timezone
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ORDER = "ld_test696751ab"
MID = "mm_TEST_iter87poll"
if sys.argv[1] == "add":
    o = db.laudo_orders.find_one({"order_id": ORDER}, {"_id": 0})
    db.med_messages.insert_one({"msg_id": MID, "order_id": ORDER, "user_id": o["user_id"], "doctor_id": o["doctor_id"], "sender": "medico",
                                "sender_name": "Dr. Teste", "text": "TEST_iter87 mensagem nova polling", "created_at": datetime.now(timezone.utc)})
    print("added")
else:
    print("deleted", db.med_messages.delete_one({"msg_id": MID}).deleted_count)
