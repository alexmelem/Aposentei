# Iter 69 UI helper: after a delay, sets the 'agendado' TEST order to laudo_assinando (with TEST autentique_link) to verify the hidden-chat refresh
import json
import sys
import time
from pymongo import MongoClient

env = {l.split("=", 1)[0]: l.split("=", 1)[1].strip().strip('"') for l in open("/app/backend/.env") if "=" in l}
db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
oid = json.load(open("/tmp/iter69_ui.json"))["orders"]["agendado"]
time.sleep(int(sys.argv[1]) if len(sys.argv) > 1 else 25)
r = db.laudo_orders.update_one({"order_id": oid}, {"$set": {"status": "laudo_assinando", "autentique_link": "https://example.com/TEST_sign69"}})
print(time.strftime("%H:%M:%S"), "updated", oid, r.modified_count, flush=True)
