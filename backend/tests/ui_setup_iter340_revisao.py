# Iter340: revisão geral de layout — cria 2 clientes TEST_ no escritório do iter336 e pega token do consumidor (somente leitura)
import json
import os

import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
st = json.load(open("/tmp/iter336.json"))
H = {"Authorization": f"Bearer {st['owner']['token']}", "X-Office-Id": st["owner"]["office_id"]}
ids = []
for n in ["TEST_i340 Ana Souza", "TEST_i340 Bruno Lima"]:
    r = requests.post(f"{API}/office/clients", headers=H, json={"name": n, "contact": "11999990000"}, timeout=30)
    print("client", r.status_code, r.text[:100])
    ids.append(r.json().get("client_id"))
c = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
print("consumer login", c.status_code, c.text[:80])
tok = c.json().get("token") or c.json().get("access_token") or c.json().get("session_token")
json.dump({"owner_token": st["owner"]["token"], "client_ids": ids, "consumer_token": tok, "consumer_raw_keys": list(c.json().keys())}, open("/tmp/iter340.json", "w"))
