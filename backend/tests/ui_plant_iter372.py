# Iter372 UI: planta agenda de 7 dias + doc não lido no caso do iter368 (setup | clean). Ids em /tmp/iter372.json
import json
import sys
from datetime import timedelta

import requests

from test_iter363_tempo_historico import API, H, OID, PDF, _per, db
from test_iter368_inicio_pericia import HOJE

F = "/tmp/iter372.json"
s = json.load(open("/tmp/iter368.json"))
if sys.argv[1] == "setup":
    ags = []
    for n, tipo in ((0, "prazo"), (2, "pericia"), (5, "audiencia")):
        a = f"ag_TESTi372u{n}"
        db.office_agenda.insert_one({"ag_id": a, "office_id": OID, "titulo": f"TEST_i372 {tipo}", "data": (HOJE + timedelta(days=n)).isoformat(), "hora": "10:00",
                                     "tipo": tipo, "status": "marcado", "client_id": s["cli"], "removido_em": None, "aviso2d_em": "x"})
        ags.append(a)
    r = requests.put(f"{API}/casos/{s['cid']}/periodos", headers=H, timeout=30,
                     json=_per([{"pid": "v1", "inicio": "1988-01-01", "fim": "2024-06-30", "empresa": "TEST i372 Ltda", "tipo": "comum"}]))
    print("per", r.status_code)
    r = requests.post(f"{API}/casos/{s['cid']}/documentos", headers=H, data={"kind": "ctps"}, files={"file": ("TEST_i372_ctps.pdf", PDF, "application/pdf")}, timeout=60)
    print("doc", r.status_code, r.text[:200])
    json.dump({"ags": ags, "doc": r.json().get("doc_id")}, open(F, "w"))
else:
    t = json.load(open(F))
    for a in t["ags"]:
        db.office_agenda.delete_one({"ag_id": a, "office_id": OID})
    if t.get("doc"):
        db.office_client_docs.delete_one({"doc_id": t["doc"], "office_id": OID})
    print("clean ok")
