# Iter369 UI: planta prorrogação hoje (título com nome) + evento hoje sem nome no título (setup | clean)
import json, sys
sys.path.insert(0, "/app/backend/tests")
from test_iter363_tempo_historico import API, H, OID, db
from test_iter368_inicio_pericia import HOJE, _inc
from datetime import timedelta
s = json.load(open("/tmp/iter368.json"))
if sys.argv[1] == "setup":
    print(_inc(s["cid"], temporaria=True, dcb=(HOJE + timedelta(days=5)).isoformat()).status_code)
    db.office_agenda.insert_one({"ag_id": "ag_TESTi369r", "office_id": OID, "titulo": "TEST_i369 Reuniao", "data": HOJE.isoformat(), "hora": "16:00", "tipo": "reuniao",
                                 "status": "marcado", "client_id": s["cli2"], "removido_em": None, "duracao_min": 60})
else:
    db.office_agenda.delete_one({"ag_id": "ag_TESTi369r", "office_id": OID})
    print("ok")
