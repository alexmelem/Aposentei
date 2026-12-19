# Iter395 UI: cria cliente TEST_ com 2 casos (um incompleto) no escritório TEST_ do setup iter336
import json, os, sys
import requests
from dotenv import load_dotenv
load_dotenv("/app/frontend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
st = json.load(open("/tmp/iter336.json"))
H = {"Authorization": f"Bearer {st['owner']['token']}"}
if sys.argv[1:] == ["clean"]:
    u = json.load(open("/tmp/iter395_ui.json"))
    for c in u.get("cases", []):
        print("del case", requests.delete(f"{API}/office/cases/{c}", headers=H, timeout=30).status_code)
    for c in u.get("clients", []):
        print("del cli", requests.delete(f"{API}/office/clients/{c}", headers=H, timeout=30).status_code)
    sys.exit(0)
if sys.argv[1:2] == ["prep"]:  # completa Tempo/Média do caso c1; prep pensao on|off
    u = json.load(open("/tmp/iter395_ui.json"))
    c = u["c1"]
    per = {"modo": "periodos", "nascimento": "1958-03-10", "sexo": "F", "periodos": [{"pid": "p1", "empresa": "TEST_Loja", "inicio": "1985-01-01", "fim": "2019-10-31"}]}
    print("per", requests.put(f"{API}/casos/{c}/periodos", headers=H, json=per, timeout=30).status_code)
    itens = [{"sid": f"s{a}{m}", "competencia": f"{m:02d}/{a}", "valor": 3000.0 + (a - 1995) * 10, "empresa": "TEST_Loja"} for a in range(1995, 2019) for m in range(1, 13)]
    print("sal", requests.put(f"{API}/casos/{c}/salarios", headers=H, json={"itens": itens, "regra": "ec103"}, timeout=60).status_code)
    on = sys.argv[2:3] == ["on"]
    pj = {"ativo": True, "obito": "2020-05-10", "nome": "TEST_Falecido"} if on else {"ativo": False}
    print("pensao", requests.put(f"{API}/casos/{c}/periodos/pensao", headers=H, json=pj, timeout=30).status_code)
    g = requests.get(f"{API}/casos/{c}/salarios", headers=H, timeout=60).json()
    print("regra", g["regra"], "indicada", g["regra_indicada"], "auto", g["regra_auto"])
    sys.exit(0)
cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_UI Cliente A"}, timeout=30).json()["client_id"]
c1 = requests.post(f"{API}/office/cases", headers=H, json={"title": "TEST_UI Caso Um", "client_id": cli}, timeout=30).json()["case_id"]
c2 = requests.post(f"{API}/office/cases", headers=H, json={"title": "TEST_UI Caso Dois", "client_id": cli}, timeout=30).json()["case_id"]
json.dump({"token": st["owner"]["token"], "client": cli, "c1": c1, "c2": c2, "clients": [cli], "cases": [c1, c2]}, open("/tmp/iter395_ui.json", "w"))
print(cli, c1, c2)
print([ (c["name"], c["client_id"]) for c in requests.get(f"{API}/office/clients", headers=H, timeout=30).json()])
