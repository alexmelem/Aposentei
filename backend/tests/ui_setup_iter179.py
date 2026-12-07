"""UI iter179: contador com folha, empresa com 2 funcionários, folha 2026-12 aberta, afastamento terminando em 3 dias, eSocial pré-carregado.
Uso: python ui_setup_iter179.py  |  python ui_setup_iter179.py cleanup"""
import json
import sys
from datetime import date, timedelta

sys.path.insert(0, "/app/backend/tests")
sys.path.insert(0, "/app/backend")
import requests  # noqa: E402
from test_iter173_folha import BASE, _office, seed  # noqa: E402

OUT = "/tmp/ui179.json"
if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    d = json.load(open(OUT))
    o = d["c"]
    for col in ("folha_empresas", "folha_funcionarios", "folha_competencias", "folha_links", "folha_eventos", "subscriptions", "offices", "office_members", "credit_grants", "cobranca_avisos"):
        seed.db[col].delete_many({"office_id": o["oid"]})
    seed.db.users.delete_many({"user_id": o["uid"]})
    print("cleaned")
    sys.exit()

c = _office("contabil")
h = c["h"]
from datetime import datetime, timezone  # noqa: E402
from server import TERMS_VERSION  # noqa: E402
seed.db.users.update_one({"user_id": c["uid"]}, {"$set": {"perfil_inicial": "contabil", "phone": "11999990000", "private_app_ack_at": datetime.now(timezone.utc), "terms_ack_version": TERMS_VERSION}})
eid = requests.post(f"{BASE}/folha/empresas", json={"razao": "TEST_ UI Otica 179", "regime": "geral", "rat_pct": 2}, headers=h, timeout=30).json()["empresa_id"]
fa = requests.post(f"{BASE}/folha/empresas/{eid}/funcionarios", json={"nome": "TEST_ Ana UI", "admissao": "2024-01-02", "salario": 3000, "cpf": "52998224725"}, headers=h, timeout=30).json()["func_id"]
fb = requests.post(f"{BASE}/folha/empresas/{eid}/funcionarios", json={"nome": "TEST_ Beto UI", "admissao": "2024-01-02", "salario": 2000, "cpf": "11144477735"}, headers=h, timeout=30).json()["func_id"]
hoje = date.today()
requests.post(f"{BASE}/folha/empresas/{eid}/funcionarios/{fb}/afastamentos", json={"tipo": "incapacidade", "inicio": (hoje - timedelta(days=30)).isoformat(), "fim": (hoje + timedelta(days=3)).isoformat()}, headers=h, timeout=30)
xml = "".join(f"<eSocial><evtBasesTrab><ideTrabalhador><cpfTrab>{cpf}</cpfTrab></ideTrabalhador><infoCpCalc><vrCpSeg>{v}</vrCpSeg><vrDescSeg>{v}</vrDescSeg></infoCpCalc></evtBasesTrab></eSocial>"
              for cpf, v in (("52998224725", "50.00"), ("99999999999", "12.00")))
r = requests.post(f"{BASE}/folha/empresas/{eid}/competencias/2026-12/esocial", files={"file": ("s.xml", xml.encode(), "text/xml")}, headers=h, timeout=30)
d = {"c": {k: c[k] for k in ("uid", "oid", "tok")}, "eid": eid, "fa": fa, "fb": fb, "esocial": r.status_code}
json.dump(d, open(OUT, "w"))
print(json.dumps(d))
