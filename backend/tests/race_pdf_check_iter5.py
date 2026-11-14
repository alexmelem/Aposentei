# Iteration 5 extra checks: concurrent retroativo/mensalidades (race), PDF procuração clause
import os, uuid, io, concurrent.futures as cf
import requests

API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
adm = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}).json()["session_token"]
AH = {"Authorization": f"Bearer {adm}"}
d = requests.post(f"{API}/auth/signup", json={"email": f"test_race_{uuid.uuid4().hex[:8]}@example.com", "password": "teste123", "name": "TEST_race"}).json()
CH = {"Authorization": f"Bearer {d['session_token']}"}
uid = d["user"]["user_id"]
print("adh", requests.post(f"{API}/adhesion", headers=CH, json={"with_lawyer": True, "accepted": True, "authorize_discount": True}).status_code)

with cf.ThreadPoolExecutor(4) as ex:
    rs = list(ex.map(lambda _: requests.post(f"{API}/admin/clients/{uid}/retroativo", headers=AH, json={"retroativo_value": 1000}).status_code, range(4)))
print("retro concurrent codes", rs)
with cf.ThreadPoolExecutor(4) as ex:
    rs = list(ex.map(lambda _: requests.post(f"{API}/admin/clients/{uid}/mensalidades", headers=AH, json={"monthly_value": 1000}).status_code, range(4)))
print("monthly concurrent codes", rs)
b = requests.get(f"{API}/billing", headers=CH).json()
print("retro count", sum(p["kind"] == "retroativo" for p in b["payments"]), "monthly count", sum(p["kind"] == "mensal" for p in b["payments"]))

# race on fresh user without any billing doc: monthly first
d2 = requests.post(f"{API}/auth/signup", json={"email": f"test_race2_{uuid.uuid4().hex[:8]}@example.com", "password": "teste123", "name": "TEST_race2"}).json()
CH2 = {"Authorization": f"Bearer {d2['session_token']}"}
requests.post(f"{API}/adhesion", headers=CH2, json={"with_lawyer": False, "accepted": True, "authorize_discount": True})
with cf.ThreadPoolExecutor(4) as ex:
    rs = list(ex.map(lambda _: requests.post(f"{API}/admin/clients/{d2['user']['user_id']}/mensalidades", headers=AH, json={"monthly_value": 1000}).status_code, range(4)))
b2 = requests.get(f"{API}/billing", headers=CH2).json()
print("fresh monthly concurrent codes", rs, "monthly count", sum(p["kind"] == "mensal" for p in b2["payments"]), "pct", b2["percentage"], "value", b2["payments"][0]["value"])

# PDF clause
g = requests.post(f"{API}/legal-docs/generate", headers=CH)
print("legal gen", g.status_code)
docs = g.json().get("documents", [])
print([ (x.get("kind"), x.get("doc_id")) for x in docs])
