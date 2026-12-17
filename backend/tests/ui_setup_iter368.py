# Iter368 UI: planta cliente + caso no escritório TEST_ do iter336 (setup | clean). Ids em /tmp/iter368.json
import json
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

from test_iter363_tempo_historico import API, H, OID, db

F = "/tmp/iter368.json"
if sys.argv[1] == "setup":
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_i368 Ana UI"}, timeout=30).json()["client_id"]
    cid = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i368 Caso Ana"}, timeout=30).json()["case_id"]
    cli2 = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_i368 Bruno UI"}, timeout=30).json()["client_id"]
    r = requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json={"modo": "periodos", "periodos": [
        {"pid": "v1", "inicio": "2015-01-01", "fim": "2024-06-30", "empresa": "TEST i368 Ltda", "tipo": "comum"}], "tempo_direto_dias": 0, "nascimento": "1970-01-01", "sexo": "M", "deficiencia_alvo": ""})
    print("per", r.status_code)
    json.dump({"cli": cli, "cli2": cli2, "cid": cid}, open(F, "w"))
    print(json.load(open(F)))
else:
    s = json.load(open(F))
    db.office_agenda.delete_many({"office_id": OID, "ref": {"$in": [f"pericia:{s['cid']}", f"prorrogacao:{s['cid']}"]}})
    db.casos_periodos.delete_many({"caso_id": s["cid"]})
    db.office_cases.delete_one({"case_id": s["cid"], "office_id": OID})
    for c in (s["cli"], s["cli2"]):
        db.office_clients.delete_one({"client_id": c, "office_id": OID})
    print("clean ok")
