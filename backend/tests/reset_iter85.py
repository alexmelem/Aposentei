# Iter 85: limpa pedidos de documento/notificações do cliente TEST de /tmp/ui78.json (só dados do cliente TEST)
import json, re
from pymongo import MongoClient
env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
d = json.load(open("/tmp/ui78.json"))
print(db.legal_doc_requests.delete_many({"user_id": d["uid"]}).deleted_count,
      db.notifications.delete_many({"user_id": d["uid"], "title": "Documento pendente"}).deleted_count)
lw = db.lawyers.find_one({"lawyer_id": "lw_carlos_mendes"})["user_id"]
print(db.notifications.delete_many({"user_id": lw, "title": "Documento recebido", "body": {"$regex": re.escape(d["first"])}}).deleted_count)
