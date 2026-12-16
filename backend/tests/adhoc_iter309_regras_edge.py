"""Iter309 adhoc: edge cases das regras (direto, sobreposição, futuro, híbrida sem rural, especial 15 anos)."""
import json, os, requests
from dotenv import load_dotenv
load_dotenv('/app/frontend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
H = {"Authorization": f"Bearer {json.load(open('/tmp/ui302.json'))['token']}"}
URL = f"{BASE}/casos/meu-caso/periodos"
def put(**b):
    body = {"modo": "periodos", "periodos": [], "tempo_direto_dias": 0, "nascimento": "1955-01-01", "sexo": "M", "deficiencia_alvo": "", **b}
    r = requests.put(URL, json=body, headers=H); return r.json()["resumo"] if r.ok else (r.status_code, r.text)
def show(t, rs):
    print("==", t, "| melhor:", rs["melhor"], "| tempo:", rs["tempo"]["texto"])
    for x in rs["regras"]: print("   ", "✓" if x["cumpre"] else "○", x["regra"], "| tempo", x["tempo"], "| falta:", x["falta"])
P = lambda pid, i, f, t="comum", **k: {"pid": pid, "inicio": i, "fim": f, "tipo": t, "grau": k.pop("grau", ""), **k}
show("direto 30 anos", put(modo="direto", tempo_direto_dias=30 * 365))
show("rural sobreposto 2x 1995-2005 (11a)", put(periodos=[P("a", "1995-01-01", "2005-12-31", "rural"), P("b", "1995-01-01", "2005-12-31", "rural")]))
show("rural futuro 2020-2035", put(periodos=[P("a", "2020-01-01", "2035-12-31", "rural")]))
show("so comum 16 anos (hibrida sem rural?)", put(periodos=[P("a", "1990-01-01", "2005-12-31")]))
show("especial 15 anos grau 15, 1990-2005", put(periodos=[P("a", "1990-01-01", "2005-12-31", "especial", grau="15")]))
show("def_inicio depois do fim", put(deficiencia_alvo="leve", periodos=[P("a", "2000-01-01", "2005-12-31", deficiencia="leve", def_inicio="2010-01-01")]))
requests.put(URL, json={"modo": "periodos", "periodos": []}, headers=H)
