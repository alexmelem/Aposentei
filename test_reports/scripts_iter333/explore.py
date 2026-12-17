# Iter333: exploração rápida do planejamento (estrutura de resultados/regras)
import json, os, requests
from dotenv import load_dotenv
load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
ST = json.load(open("/tmp/ui_iter327.json"))
H = {"Authorization": f"Bearer {ST['cons']['token']}"}
PER = {"modo": "periodos", "nascimento": "1962-02-17", "sexo": "M",
       "periodos": [{"pid": "p1", "inicio": "1990-01-01", "fim": "2026-11-30", "empresa": "TEST_Empresa", "tipo": "comum"}]}
r = requests.put(f"{API}/casos/meu-caso/periodos", headers=H, json=PER, timeout=60); print("per", r.status_code, r.text[:150])
o = requests.get(f"{API}/casos/meu-caso/planejamento", headers=H, timeout=90).json()
print("falta", o["falta"], "alvo", o["alvo"])
for c in o["resultados"]:
    print(c["id"], c["nome"], "maior=", (c.get("maior") or {}).get("regra"))
    for g in c["regras"]:
        print("   ", g["regra"], g["data"], g["ordem"], g.get("valor"))
