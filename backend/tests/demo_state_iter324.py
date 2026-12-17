"""Iter324: login demo (revisao@aposentei.com), mostra estado de periodos/parecer, salva token em /tmp/demo324.json.
Uso: python demo_state_iter324.py [restaurar]"""
import json
import os
import sys

import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"

r = requests.post(f"{BASE}/auth/login", json={"email": "revisao@aposentei.com", "password": "Revisao2026"}, timeout=30)
j = r.json()
tok = j["session_token"]
h = {"Authorization": f"Bearer {tok}"}
json.dump({"token": tok, "user": j.get("user")}, open("/tmp/demo324.json", "w"))
print("login", r.status_code, (j.get("user") or {}).get("user_id"))
p = requests.get(f"{BASE}/casos/meu-caso/periodos", headers=h, timeout=30)
print("periodos", p.status_code, p.text[:600])
if "restaurar" in sys.argv:
    body = {"modo": "periodos", "periodos": []}
    if len(sys.argv) > 2:
        body = json.load(open(sys.argv[2]))
    u = requests.put(f"{BASE}/casos/meu-caso/periodos", json=body, headers=h, timeout=30)
    print("restaurar", u.status_code, u.text[:300])
ph = requests.get(f"{BASE}/casos/meu-caso/parecer-hibrido", headers=h, timeout=30)
print("parecer", ph.status_code, ph.text[:600])
