# Iter329: checa página de serviço (consumidor) para bpc-loas e simulacao-aposentadoria
import json, os, sys, requests
from dotenv import load_dotenv
load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
ST = json.load(open("/tmp/ui_iter327.json"))
path = sys.argv[1]
for k in ("cons", "esc"):
    for slug in ("bpc-loas", "simulacao-aposentadoria", "simulacao-beneficio"):
        r = requests.get(f"{API}{path.format(slug=slug)}", headers={"Authorization": f"Bearer {ST[k]['token']}"}, timeout=30)
        j = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        print(k, slug, r.status_code, {x: j.get(x) for x in ("liberado", "pronto")} if isinstance(j, dict) else "")
