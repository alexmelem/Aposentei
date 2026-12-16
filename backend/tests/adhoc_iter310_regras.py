"""Iter310 adhoc: TP-06, idade do especial 55/58/60, plural, desconsiderar tira do tempo."""
import json, os, requests
from dotenv import load_dotenv
load_dotenv('/app/frontend/.env')
URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api/casos/meu-caso/periodos"
H = {"Authorization": f"Bearer {json.load(open('/tmp/ui302.json'))['token']}"}
P = lambda pid, i, f, t="comum", **k: {"pid": pid, "inicio": i, "fim": f, "tipo": t, "grau": k.pop("grau", ""), **k}
def put(**b):
    body = {"modo": "periodos", "periodos": [], "tempo_direto_dias": 0, "nascimento": "1975-01-01", "sexo": "M", "deficiencia_alvo": "", **b}
    return requests.put(URL, json=body, headers=H)
r = put(deficiencia_alvo="leve", periodos=[P("a", "2000-01-01", "2005-12-31", deficiencia="leve", def_inicio="2010-01-01")])
print("TP-06:", r.status_code, r.json().get("detail"))
for g, nasc in (("15", "1975-01-01"), ("15", "1970-01-01"), ("20", "1970-01-01"), ("20", "1967-01-01"), ("25", "1967-01-01"), ("25", "1965-01-01")):
    rs = put(nascimento=nasc, periodos=[P("a", "1985-01-01", "2011-12-31", "especial", grau=g)]).json()["resumo"]
    x = next(x for x in rs["regras"] if x["regra"].startswith(f"Especial {g}"))
    print(f"especial {g} nasc {nasc}: cumpre={x['cumpre']} nec={x.get('necessario')} falta={x['falta']}")
rs = put(periodos=[P("a", "2020-01-01", "2021-02-01")]).json()["resumo"]
print("plural 1a1m1d:", rs["tempo"]["texto"])
rs = put(periodos=[P("a", "2020-01-01", "2020-01-01")]).json()["resumo"]
print("plural 1 dia:", rs["tempo"]["texto"])
rs1 = put(periodos=[P("a", "2000-01-01", "2009-12-31"), P("b", "2010-01-01", "2019-12-31")]).json()["resumo"]["tempo"]["texto"]
rs2 = put(periodos=[P("a", "2000-01-01", "2009-12-31"), P("b", "2010-01-01", "2019-12-31", desconsiderar=True)]).json()["resumo"]["tempo"]["texto"]
print("desconsiderar:", rs1, "->", rs2)
requests.put(URL, json={"modo": "periodos", "periodos": []}, headers=H)
