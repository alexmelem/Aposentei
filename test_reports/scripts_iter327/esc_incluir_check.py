# Iter327: escritório - GET periodos mostra CNIS automático; incluir 1 da prévia -> quantos ficam?
import json, os, requests
from dotenv import load_dotenv
load_dotenv("/app/frontend/.env")
B = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
S = json.load(open("/tmp/ui_iter327.json"))
h = {"Authorization": f"Bearer {S['esc']['token']}"}
c = S["esc"]["case_id"]
g = requests.get(f"{B}/casos/{c}/periodos", headers=h).json()
print("antes GET periodos:", len(g["periodos"]))
p = requests.get(f"{B}/casos/{c}/periodos/previa-cnis", headers=h).json()
print("previa novos:", len(p["novos"]), "ja:", p["ja_incluidos"])
r = requests.post(f"{B}/casos/{c}/periodos/incluir-cnis", headers=h, json={"pids": [p["novos"][0]["pid"]]})
print("incluir:", r.status_code, len(r.json().get("periodos", [])))
g = requests.get(f"{B}/casos/{c}/periodos", headers=h).json()
print("depois GET periodos:", len(g["periodos"]))
# salarios escritório GET (auto?) 
s = requests.get(f"{B}/casos/{c}/salarios", headers=h).json()
print("esc salarios itens (GET sem importar):", len(s.get("itens") or []))
