# Iter335: confere caso criado no espaço certo (via API pública)
import json, os, sys, requests
from dotenv import load_dotenv
load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
D = json.load(open("/tmp/ui_iter327.json"))
k, case = sys.argv[1], sys.argv[2]
h = {"Authorization": f"Bearer {D[k]['token']}", "X-Office-Id": D[k]["office_id"]}
cs = requests.get(f"{API}/office/cases", headers=h, timeout=30).json()
hit = [c for c in cs if c["case_id"] == case]
print("in office", D[k]["office_id"], "->", bool(hit), hit[0].get("title") if hit else None, hit[0].get("client_id") if hit else None)
cl = requests.get(f"{API}/office/clients", headers=h, timeout=30).json()
print("TEST_Novo clients:", [(c["client_id"], c["name"]) for c in cl if c["name"].startswith("TEST_Novo")])
