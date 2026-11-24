# Cleanup only the data created by test_iteration69_med_chat_fixes.py + UI run (ids from /tmp/iter69_state_run*.json)
import glob
import json
from pymongo import MongoClient

env = {l.split("=", 1)[0]: l.split("=", 1)[1].strip().strip('"') for l in open("/app/backend/.env") if "=" in l}
db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
for f in sorted(set(glob.glob("/tmp/iter69_state_run*.json"))):
    st = json.load(open(f))
    uids = [u["user_id"] for u in st["users"]]
    oids = st["orders"]
    print(f, "orders", db.laudo_orders.delete_many({"order_id": {"$in": oids}}).deleted_count)
    print("msgs", db.med_messages.delete_many({"order_id": {"$in": oids}}).deleted_count)
    docs = [d["doc_id"] for d in db.documents.find({"user_id": {"$in": uids}}, {"doc_id": 1})]
    print("docs", db.documents.delete_many({"user_id": {"$in": uids}}).deleted_count)
    print("exam_links", db.exam_links.delete_many({"doc_id": {"$in": docs}}).deleted_count)
    print("folder_links", db.med_folder_links.delete_many({"order_id": {"$in": oids}}).deleted_count)
    print("audit", db.audit_log.delete_many({"order_id": {"$in": oids}}).deleted_count)
    for c in ("notifications", "user_sessions", "triages"):
        print(c, db[c].delete_many({"user_id": {"$in": uids}}).deleted_count)
    print("users", db.users.delete_many({"user_id": {"$in": uids}}).deleted_count)
