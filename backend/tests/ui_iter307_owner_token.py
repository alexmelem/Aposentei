"""UI iter307: pega o token do dono de teste (test_owner_desat) para abrir o escritório na UI. Uso: python ui_iter307_owner_token.py"""
import os
import requests
from dotenv import load_dotenv
load_dotenv('/app/frontend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
r = requests.post(f"{BASE}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
print(r.status_code)
open("/tmp/owner307.txt", "w").write(r.json().get("session_token") or r.json().get("token") or "")
