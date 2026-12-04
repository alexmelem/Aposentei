"""Limpeza iter123: apaga só as contas gravadas em /tmp/it123_users.json + a conta do acesso por código (e-mail em /tmp/it123_e1), pelos user_id."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import DB
us = json.load(open("/tmp/it123_users.json"))
uids = [u["user_id"] for u in us.values()]
e1 = open("/tmp/it123_e1").read().strip()
u = DB.users.find_one({"email": e1}, {"_id": 0, "user_id": 1})
if u: uids.append(u["user_id"])
for uid in uids:
    for o in DB.offices.find({"owner_user_id": uid}, {"_id": 0, "office_id": 1}):
        DB.office_members.delete_many({"office_id": o["office_id"]}); DB.offices.delete_one({"office_id": o["office_id"]}); print("office", o["office_id"])
    DB.user_sessions.delete_many({"user_id": uid})
    print("user", uid, DB.users.delete_one({"user_id": uid}).deleted_count)
