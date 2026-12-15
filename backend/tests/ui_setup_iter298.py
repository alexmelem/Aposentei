"""Iter298 UI: cria (setup) ou apaga (cleanup) um espaço TEST_ empresa com assinatura ilim_empresa. Uso: python ui_setup_iter298.py setup|cleanup"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_iter298_v6_fiscal_servicos as t  # noqa: E402

OUT = "/tmp/ui298.json"
if sys.argv[1] == "setup":
    out = {}
    for k, plano in (("empresa", "ilim_empresa"), ("contabil", "ilim_contador")):
        c = t._novo(k, plano)
        out[k] = {"uid": c["uid"], "oid": c["oid"], "tok": c["h"]["Authorization"].split()[1]}
    json.dump(out, open(OUT, "w"))
    print(json.dumps(out))
else:
    for c in json.load(open(OUT)).values():
        for col in ("franquia_mes", "office_clients"):
            t.seed.db[col].delete_many({"office_id": c["oid"]})
        t.seed.apagar(c["uid"], [c["oid"]])
    print("cleanup ok")
