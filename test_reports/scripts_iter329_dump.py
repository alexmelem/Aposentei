# Iter329: dump planejamento do caso (diagnóstico)
import json, os, sys, requests
from dotenv import load_dotenv
load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
ST = json.load(open("/tmp/ui_iter327.json"))
k = sys.argv[1] if len(sys.argv) > 1 else "esc"
h = {"Authorization": f"Bearer {ST[k]['token']}"}
c = "meu-caso"
if k == "esc":
    h["X-Office-Id"] = ST[k]["office_id"]; c = ST[k]["case_id"]
d = requests.get(f"{API}/casos/{c}/planejamento", headers=h, timeout=90).json()
print({x: d.get(x) for x in ("falta", "media_hoje", "competencias", "tempo_hoje", "sem_salarios", "piso", "teto")})
for r in d["resultados"]:
    print("==", r["nome"], r["categoria"], r["mensal"], "prim:", (r["primeira"] or {}).get("data"), (r["primeira"] or {}).get("valor"), "maior:", (r["maior"] or {}).get("valor"), (r["maior"] or {}).get("data"))
    for g in r["regras"]:
        print("   ", g["regra"], g["data"], g["idade"], g["percentual"], g["valor"], g["custo_ate"], g["meses_ate"])
