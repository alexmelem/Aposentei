# Iter274 ad-hoc: grau do especial/deficiência chega nas regras? cenários mudam com o grau?
import json, os, subprocess, requests
from dotenv import load_dotenv
load_dotenv('/app/frontend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
S = os.path.join(os.path.dirname(__file__), "ui_setup_iter274.py")
subprocess.run(["python", S, "setup"], check=True)
d = json.load(open("/tmp/ui274.json"))
s = requests.Session(); s.headers.update({"Authorization": f"Bearer {d['tok']}"})
try:
    ks = [p["chave"] for p in s.get(f"{API}/tempo/quadro").json()["quadro"]["periodos"]]
    for g in ("25", "15"):
        for k in ks:
            r = s.put(f"{API}/tempo/tipo", json={"chave": k, "tipo": "especial", "grau": g}).json()
        print("ESPECIAL", g, [(c["rotulo"], c["situacao"], c["regra"], c["base"]) for c in r["cenarios"]], dict(r["quadro"]["parametros"]).get("Base do cálculo"))
        rg = s.get(f"{API}/conference/{d['cid']}/regras").json()
        print("  regras", [(x.get("regra"), x.get("cumpre") or x.get("situacao") or x.get("status")) for x in rg.get("regras_analise") or []][:6])
    for g in ("leve", "grave"):
        for k in ks:
            r = s.put(f"{API}/tempo/tipo", json={"chave": k, "tipo": "deficiente", "grau": g}).json()
        print("PCD", g, [(c["rotulo"], c["situacao"], c["regra"], c["base"]) for c in r["cenarios"]])
        rg = s.get(f"{API}/conference/{d['cid']}/regras").json()
        print("  regras", [(x.get("regra"), x.get("cumpre") or x.get("situacao") or x.get("status")) for x in rg.get("regras_analise") or []][:6])
    print("keys regra", list((rg.get("regras_analise") or [{}])[0].keys()))
finally:
    subprocess.run(["python", S, "cleanup"], check=True)
