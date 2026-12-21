# iter430: soft-delete only the cases created by UI tests in demo spaces (by id) and restore demo active space to Jurídico
import os
import sys

import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
CASES = [("of_demo_escritorio", "cs_a445177b775f"), ("of_demo_contabil", "cs_77014264bea1")] + [tuple(a.split(":")) for a in sys.argv[1:]]

tok = requests.post(f"{BASE_URL}/api/auth/senha/entrar", json={"cpf": "52998224725", "senha": "Revisao2026"}, timeout=30).json()["session_token"]
h = {"Authorization": f"Bearer {tok}"}
for oid, cid in CASES:
    print(oid, requests.post(f"{BASE_URL}/api/espacos/ativo", json={"office_id": oid}, headers=h, timeout=30).status_code,
          "delete", cid, requests.delete(f"{BASE_URL}/api/office/cases/{cid}", headers=h, timeout=30).status_code)
print("restore", requests.post(f"{BASE_URL}/api/espacos/ativo", json={"office_id": "of_demo_escritorio"}, headers=h, timeout=30).json())
print("me perfil_inicial:", requests.get(f"{BASE_URL}/api/auth/me", headers=h, timeout=30).json().get("perfil_inicial"))
