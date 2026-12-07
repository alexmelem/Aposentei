"""UI iter176: contador com folha (empresa, 2 funcionários, set/2026 fechada, out/2026 aberta) e contador sem folha.
Uso: python ui_setup_iter176.py  |  python ui_setup_iter176.py cleanup"""
import json
import sys
from datetime import date, timedelta

sys.path.insert(0, "/app/backend/tests")
sys.path.insert(0, "/app/backend")
import requests  # noqa: E402
from test_iter173_folha import BASE, _office, seed  # noqa: E402

OUT = "/tmp/ui176.json"
if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    d = json.load(open(OUT))
    for k in ("c", "sem"):
        o = d[k]
        for col in ("folha_empresas", "folha_funcionarios", "folha_competencias", "folha_links", "subscriptions", "offices", "office_members", "credit_grants", "cobranca_avisos", "billing_orders"):
            seed.db[col].delete_many({"office_id": o["oid"]})
        seed.db.users.delete_many({"user_id": o["uid"]})
    print("cleaned")
    sys.exit()

c, sem = _office("contabil"), _office("contabil")
seed.db.subscriptions.update_one({"office_id": sem["oid"]}, {"$unset": {"folha": 1}})
h = c["h"]
e = requests.post(f"{BASE}/folha/empresas", json={"razao": "TEST_ UI Padaria", "cnpj": "11222333000181", "regime": "geral", "rat_pct": 2}, headers=h, timeout=30).json()
eid = e["empresa_id"]
fa = requests.post(f"{BASE}/folha/empresas/{eid}/funcionarios", json={"nome": "TEST_ Ana UI", "admissao": (date.today() - timedelta(days=700)).isoformat(), "salario": 3000, "email": "delivered+ana@resend.dev"}, headers=h, timeout=30).json()
fb = requests.post(f"{BASE}/folha/empresas/{eid}/funcionarios", json={"nome": "TEST_ Beto UI", "admissao": "2025-01-10", "salario": 2200}, headers=h, timeout=30).json()
u = f"{BASE}/folha/empresas/{eid}/competencias/2026-09"
requests.put(u, json={"lancamentos": {fa["func_id"]: {"he50": 6, "outros_proventos": 120}, fb["func_id"]: {"outros_descontos": 40}}}, headers=h, timeout=30)
requests.post(f"{u}/status", params={"status": "fechada"}, headers=h, timeout=30)
d = {"c": {k: c[k] for k in ("uid", "oid", "tok")}, "sem": {k: sem[k] for k in ("uid", "oid", "tok")}, "eid": eid, "fa": fa["func_id"], "fb": fb["func_id"]}
json.dump(d, open(OUT, "w"))
print(json.dumps(d))
