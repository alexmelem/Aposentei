# Iteration 5: prepare TEST_ users for UI tests (billing user with full demo billing; fresh user for adhesion/debit)
import os, uuid, json, requests
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
adm = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}).json()["session_token"]
AH = {"Authorization": f"Bearer {adm}"}
out = {}
for tag in ("uibill", "uifresh", "uiadmin"):
    email = f"test_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{API}/auth/signup", json={"email": email, "password": "teste123", "name": f"TEST_{tag}"}).json()
    out[tag] = {"email": email, "user_id": d["user"]["user_id"], "token": d["session_token"]}
b = out["uibill"]; CH = {"Authorization": f"Bearer {b['token']}"}
requests.post(f"{API}/adhesion", headers=CH, json={"with_lawyer": True, "accepted": True, "authorize_discount": True})
requests.post(f"{API}/admin/clients/{b['user_id']}/case-update", headers=AH, json={"status": "deferido", "text": ""})
print(requests.post(f"{API}/admin/clients/{b['user_id']}/retroativo", headers=AH, json={"retroativo_value": 10000}).status_code)
print(requests.post(f"{API}/admin/clients/{b['user_id']}/mensalidades", headers=AH, json={"monthly_value": 1500}).status_code)
a = out["uiadmin"]; CA = {"Authorization": f"Bearer {a['token']}"}
requests.post(f"{API}/adhesion", headers=CA, json={"with_lawyer": True, "accepted": True, "authorize_discount": True})
print(requests.post(f"{API}/debit-authorization", headers=CA, json={"method": "prevsempre", "uf": "SP", "own_account": True, "legal_rep": False, "subsistence_ok": True, "authorize": True}).status_code)
json.dump(out, open("/tmp/ui_users.json", "w"))
print(json.dumps({k: {"email": v["email"], "user_id": v["user_id"]} for k, v in out.items()}))
