"""Iter278 UI: 'up' cria dono TEST_ de contabilidade com 1 cliente (CNPJ 11222333000181) e 1 caso. Token em /tmp/ui278.json. 'down' apaga só o criado aqui."""
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import requests  # noqa: E402
from test_iter278_assistente_contabil import API, seed  # noqa: E402

F = "/tmp/ui278.json"
if sys.argv[1] == "up":
    uid, tok = seed.criar_usuario("TEST_ Iter278 UI Dono")
    seed.db.users.update_one({"user_id": uid}, {"$set": {"perfil_inicial": "contabil", "ia_consent_at": dt.datetime.now(dt.timezone.utc)}})
    h = {"Authorization": f"Bearer {tok}"}
    oid = requests.post(f"{API}/offices", json={"name": "TEST_ Iter278 UI Contábil", "kind": "contabil"}, headers=h, timeout=60).json()["office_id"]
    requests.post(f"{API}/me/private-ack", headers=h, timeout=30)
    cli = requests.post(f"{API}/office/clients", json={"name": "TEST_ Empresa UI Ltda"}, headers=h, timeout=60).json()["client_id"]
    seed.db.office_clients.update_one({"client_id": cli, "office_id": oid}, {"$set": {"cpf": "11222333000181"}})
    cli2 = requests.post(f"{API}/office/clients", json={"name": "TEST_ Cliente Sem Caso"}, headers=h, timeout=60).json()["client_id"]
    seed.db.office_clients.update_one({"client_id": cli2, "office_id": oid}, {"$set": {"cpf": "11444777000161"}})
    case = requests.post(f"{API}/office/cases", json={"client_id": cli, "title": "TEST_ Caso UI"}, headers=h, timeout=60).json()["case_id"]
    json.dump({"uid": uid, "oid": oid, "token": tok, "cli": cli, "cli2": cli2, "case": case}, open(F, "w"))
    print("up", oid, cli, cli2, case)
else:
    st = json.load(open(F))
    for col in ("office_clients", "office_cases", "case_events", "notifications", "motor_resultados", "motor_consultas", "consultas_servico"):
        seed.db[col].delete_many({"office_id": st["oid"]})
    seed.db.notifications.delete_many({"user_id": st["uid"]})
    seed.apagar(st["uid"], [st["oid"]])
    print("down ok")
