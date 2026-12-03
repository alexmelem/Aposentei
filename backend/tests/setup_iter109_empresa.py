# Iteração 109: cria 1 usuário TEST empresa (test_emp_xxxxxxxx@exemplo.com) com escritório kind=empresa e ack do aviso privado
import os, uuid, json, requests
from dotenv import load_dotenv
load_dotenv("/app/frontend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
email = f"test_emp_{uuid.uuid4().hex[:8]}@exemplo.com"
r = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "Teste123!", "name": "TEST Empresa User",
                                                   "phone": "11987654321", "accept_terms": True}, timeout=30)
assert r.status_code == 200, r.text
tok = r.json()["session_token"]
h = {"Authorization": f"Bearer {tok}"}
print("ack", requests.post(f"{BASE}/api/me/private-ack", headers=h, timeout=30).status_code)
o = requests.post(f"{BASE}/api/offices", headers=h, json={"name": "TEST_Empresa UI 109", "kind": "empresa"}, timeout=30)
print("office", o.status_code)
mine = requests.get(f"{BASE}/api/offices/mine", headers=h, timeout=30).json()
print(json.dumps({"email": email, "office_id": mine[0]["office_id"], "token": tok}))
