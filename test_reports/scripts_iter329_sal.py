# Iter329: lança salários TEST no meu-caso do consumidor (2000/mês desde 07/1994) para checar o planejamento com média
import json, os, requests
from dotenv import load_dotenv
load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
ST = json.load(open("/tmp/ui_iter327.json"))
h = {"Authorization": f"Bearer {ST['cons']['token']}"}
it = [{"sid": f"s{y}{m}", "competencia": f"{m:02d}/{y}", "valor": 2000.0} for y in range(1994, 2027) for m in range(1, 13) if (y, m) >= (1994, 7) and (y, m) <= (2026, 11)]
r = requests.put(f"{API}/casos/meu-caso/salarios", headers=h, json={"itens": it}, timeout=90)
print(r.status_code, r.text[:300])
