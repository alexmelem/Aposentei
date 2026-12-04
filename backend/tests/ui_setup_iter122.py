"""UI setup iter122: cria contas TEST_ novas (sem perfil_inicial). `python ui_setup_iter122.py cleanup` apaga só pelos ids gravados."""
import json
import os
import sys

import requests

sys.path.insert(0, os.path.dirname(__file__))
from test_iter122_perfil_pin_cpf_desconto import BASE, DB, fmt, gerar_cpf, plantar_pin_code  # noqa: E402

ARQ = "/tmp/it122_users.json"


def novo(tag):
    import uuid
    email = f"test_it122ui_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha122", "name": f"TEST_ UI {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    r.raise_for_status()
    d = r.json()
    return {"email": email, "password": "TEST_senha122", "user_id": d["user"]["user_id"], "token": d["session_token"]}


if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    us = json.load(open(ARQ))
    for u in us.values():
        uid = u["user_id"]
        for o in DB.offices.find({"owner_user_id": uid}, {"_id": 0, "office_id": 1}):
            DB.office_members.delete_many({"office_id": o["office_id"]})
            DB.offices.delete_one({"office_id": o["office_id"]})
            print("office removido", o["office_id"])
        DB.pin_reset_codes.delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    print("ok cleanup")
else:
    us = {k: novo(k) for k in ("esc", "cons", "pin", "cria", "cont")}
    us["pin"]["cpf"] = gerar_cpf()
    DB.users.update_one({"user_id": us["pin"]["user_id"]}, {"$set": {"cpf": us["pin"]["cpf"], "perfil_inicial": "consumidor"}})
    requests.put(f"{BASE}/auth/pin", json={"pin": "1357"}, headers={"Authorization": f"Bearer {us['pin']['token']}"}, timeout=30).raise_for_status()
    us["cria"]["cpf"] = gerar_cpf()
    DB.users.update_one({"user_id": us["cria"]["user_id"]}, {"$set": {"cpf": fmt(us["cria"]["cpf"]), "perfil_inicial": "consumidor"}})
    json.dump(us, open(ARQ, "w"))
    print(json.dumps({k: {"email": v["email"], "cpf": v.get("cpf")} for k, v in us.items()}))
