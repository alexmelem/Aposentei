"""Iteration 103 cleanup: restore curto@x.com invite, remove TEST case cs_f3cf83179b8c (and its parties/conflict records) and TEST integrity alert."""
from pymongo import MongoClient

_env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l and not l.startswith("#"))
DB = MongoClient(_env["MONGO_URL"].strip('"'))[_env["DB_NAME"].strip('"')]
OID, CID = "of_a9afc3c07a08", "cs_f3cf83179b8c"
r = DB.office_members.update_one({"office_id": OID, "email": "curto@x.com", "status": "inativo"},
                                 {"$set": {"status": "convidado", "invite_token": "1JdYkPbxnLS5woMnYr_UIVO9EjEKyAX0"}, "$unset": {"deactivated_at": "", "deactivated_by": ""}})
print("curto restored:", r.modified_count)
case = DB.office_cases.find_one({"office_id": OID, "case_id": CID}, {"_id": 0, "title": 1})
print("case:", case)
if case and case["title"].startswith("TEST_"):
    print("parties:", DB.case_parties.delete_many({"office_id": OID, "case_id": CID}).deleted_count)
    print("conflict_log:", DB.conflict_log.delete_many({"office_id": OID, "case_id": CID}).deleted_count)
    print("events:", DB.case_events.delete_many({"office_id": OID, "case_id": CID}).deleted_count)
    print("case:", DB.office_cases.delete_one({"office_id": OID, "case_id": CID}).deleted_count)
    if not DB.conflict_log.count_documents({"office_id": OID}):
        print("head:", DB.case_heads.delete_one({"_id": f"conf:{OID}"}).deleted_count)
print("alert:", DB.integrity_alerts.delete_one({"key": "TESTkey123", "office_id": "of_TEST"}).deleted_count)
print("members now:", list(DB.office_members.find({"office_id": OID}, {"_id": 0, "email": 1, "status": 1})))
