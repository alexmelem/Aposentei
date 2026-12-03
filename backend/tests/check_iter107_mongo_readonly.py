# Iter107: read-only Mongo check that marketplace collections were purged (no writes)
import os
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
for c in ("mural_posts", "pro_sessions", "pro_payouts", "lawyer_payouts", "laudo_orders", "legal_meetings", "appointments", "procuracoes",
          "legal_messages", "med_messages", "legal_folder_links", "med_folder_links", "exam_links", "leads", "chat_messages", "chat_reports",
          "lawyers", "doctors"):
    print(c, db[c].count_documents({}))
print("users lawyer/doctor:", db.users.count_documents({"role": {"$in": ["lawyer", "doctor"]}}))
print("users total:", db.users.count_documents({}))
print("roles:", db.users.distinct("role"))
print("notif encerrado:", db.notifications.count_documents({"title": {"$in": ["Atendimento com profissional encerrado", "A contratação direta pelo app foi encerrada"]}}))
print("notif regex profissional encerrad:", db.notifications.count_documents({"title": {"$regex": "encerrad", "$options": "i"}}))
print("launch_cleanups:", list(db.launch_cleanups.find({"key": "marketplace_purge_2026_12"}, {"_id": 0})))
for e in ("teste@inssfacil.com", "equipe@inssfacil.com", "alexmelem@hotmail.com", "revisao@aposentei.com", "test_owner_desat@exemplo.com"):
    u = db.users.find_one({"email": e}, {"_id": 0, "role": 1, "user_id": 1})
    print(e, u)
print("normas quarantine:", db.normas_quarantine.count_documents({}) if "normas_quarantine" in db.list_collection_names() else "n/a")
print([c for c in db.list_collection_names() if "norma" in c])
