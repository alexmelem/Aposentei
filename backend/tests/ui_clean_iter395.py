# Iter395: apaga os clientes/casos criados pelos testes iter394/395 no escritório TEST_ do setup iter336 (só nomes TEST_ criados aqui)
import json, os
import requests
from dotenv import load_dotenv
load_dotenv("/app/frontend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
st = json.load(open("/tmp/iter336.json"))
H = {"Authorization": f"Bearer {st['owner']['token']}"}
NOMES = {"TEST_UI Cliente A", "TEST_UI Novo B", "TEST_Cliente Ret395", "TEST_Cliente Prev"}
clis = [c for c in requests.get(f"{API}/office/clients", headers=H, timeout=30).json() if c["name"] in NOMES]
ids = {c["client_id"] for c in clis}
for cs in requests.get(f"{API}/office/cases", headers=H, timeout=30).json():
    if cs.get("client_id") in ids:
        print("del case", cs["case_id"], requests.delete(f"{API}/office/cases/{cs['case_id']}", headers=H, timeout=30).status_code)
for c in clis:
    print("del cli", c["name"], requests.delete(f"{API}/office/clients/{c['client_id']}", headers=H, timeout=30).status_code)
print("restam clientes:", len(requests.get(f"{API}/office/clients", headers=H, timeout=30).json()))
