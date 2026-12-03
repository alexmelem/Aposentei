"""Iteration 103 UI setup/restore: inspects test_owner_desat office members; --restore puts curto@x.com back to its original status; --alert inserts/removes TEST alert."""
import sys
from datetime import datetime, timezone
from pymongo import MongoClient

_env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l and not l.startswith("#"))
DB = MongoClient(_env["MONGO_URL"].strip('"'))[_env["DB_NAME"].strip('"')]
u = DB.users.find_one({"email": "test_owner_desat@exemplo.com"}, {"_id": 0, "user_id": 1})
mems = list(DB.office_members.find({"user_id": u["user_id"], "status": "ativo"}, {"_id": 0, "office_id": 1, "role": 1}))
print("owner offices:", mems)
for m in mems:
    for x in DB.office_members.find({"office_id": m["office_id"]}, {"_id": 0, "email": 1, "status": 1, "role": 1, "user_id": 1}):
        print("  ", x)
    print("   cases:", list(DB.office_cases.find({"office_id": m["office_id"]}, {"_id": 0, "case_id": 1, "title": 1})))
arg = sys.argv[1] if len(sys.argv) > 1 else ""
if arg.startswith("--restore="):
    st = arg.split("=", 1)[1]
    r = DB.office_members.update_one({"office_id": mems[0]["office_id"], "email": "curto@x.com", "status": "inativo"}, {"$set": {"status": st}, "$unset": {"deactivated_at": "", "deactivated_by": ""}})
    print("restored curto@x.com ->", st, r.modified_count)
if arg == "--alert":
    DB.integrity_alerts.insert_one({"key": "TESTkey123", "job": "integridade", "office_id": "of_TEST", "artifact_id": "af_TEST", "numero": 1, "tipo": "hash_divergente",
                                    "severidade": "alta", "detalhe": "teste", "open": True, "at": datetime.now(timezone.utc)})
    print("alert inserted")
if arg == "--alert-del":
    print("alert deleted", DB.integrity_alerts.delete_one({"key": "TESTkey123", "office_id": "of_TEST"}).deleted_count)
