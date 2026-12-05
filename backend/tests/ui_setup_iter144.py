"""UI setup iter144: convite TEST_ (escritório TEST_), conta antiga TEST_ sem CPF com código plantado.
Uso: python ui_setup_iter144.py setup | cleanup. Grava /tmp/it144_ui.json."""
import json, sys, uuid
from datetime import datetime, timezone, timedelta
sys.path.insert(0, "/app/backend/tests")
from test_iter143_limpeza_jobs import DB, _cpf
from test_iter144_conta_antiga_convite import _hash

F = "/tmp/it144_ui.json"
cmd = (sys.argv[1:] or ["setup"])[0]
if cmd == "cleanup":
    o = json.load(open(F))
    uids = set(o["users"]) | {u["user_id"] for u in DB.users.find({"name": {"$regex": "^TEST_Iter144"}}, {"user_id": 1}) if u["user_id"] in o.get("ui_uids", [])}
    for e in o["emails"]:
        u = DB.users.find_one({"email": e}, {"user_id": 1})
        if u:
            uids.add(u["user_id"])
    for cpf in o["cpfs"]:
        u = DB.users.find_one({"cpf": cpf}, {"user_id": 1, "name": 1})
        if u and str(u.get("name", "")).startswith("TEST_"):
            uids.add(u["user_id"])
    for uid in uids:
        for c in ("pin_reset_codes", "user_sessions", "espaco_ativo"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid, "name": {"$regex": "^TEST_"}})
    DB.office_members.delete_many({"office_id": o["office_id"]})
    DB.offices.delete_one({"office_id": o["office_id"]})
    print("cleanup ok", uids)
    sys.exit(0)
now = datetime.now(timezone.utc)
oid = f"of_t144ui{uuid.uuid4().hex[:6]}"
DB.offices.insert_one({"office_id": oid, "name": "TEST_Escritorio UI144", "kind": "escritorio", "owner_user_id": "user_b97dfe64915f", "active": True, "created_at": now})
conv_email = f"test_iter144_ui_{uuid.uuid4().hex[:6]}@exemplo.com"
tok = "TEST" + uuid.uuid4().hex
DB.office_members.insert_one({"user_id": None, "email": conv_email, "role": "advogado", "status": "convidado", "invited_by": "user_b97dfe64915f", "created_at": now, "office_id": oid, "invite_token": tok})
uid = f"user_t144ui{uuid.uuid4().hex[:6]}"
ant_email = f"test_iter144_ant_{uuid.uuid4().hex[:6]}@exemplo.com"
DB.users.insert_one({"user_id": uid, "email": ant_email, "name": "TEST_Iter144 Antiga UI", "role": "user", "provider": "email", "phone": "11987654321", "perfil_inicial": "consumidor", "created_at": now})
DB.pin_reset_codes.insert_one({"user_id": uid, "code_hash": _hash("246810"), "expires_at": now + timedelta(minutes=30), "used_at": None, "tentativas": 0, "created_at": now + timedelta(minutes=10)})
DB.contas_cpf_ip.delete_many({})
o = {"office_id": oid, "token": tok, "conv_email": conv_email, "conv_cpf": _cpf(), "esc_cpf": _cpf(), "ant_uid": uid, "ant_email": ant_email, "ant_cpf": _cpf(), "codigo": "246810",
     "users": [uid], "emails": [conv_email, ant_email]}
o["cpfs"] = [o["conv_cpf"], o["esc_cpf"], o["ant_cpf"]]
json.dump(o, open(F, "w"))
print(json.dumps(o))
