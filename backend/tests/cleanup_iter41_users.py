# Iteration 41 cleanup: delete only the TEST_ users created by seed_iter41_ui.py (by user_id)
import json, os, requests
B = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
u = json.load(open("/tmp/iter41_users.json"))
r = requests.post(f"{B}/api/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"})
print("admin login", r.status_code)
h = {"Authorization": "Bearer " + r.json()["session_token"]}
for k, v in u.items():
    d = requests.delete(f"{B}/api/admin/clients/{v['user_id']}", headers=h)
    chk = requests.post(f"{B}/api/auth/login", json={"email": v["email"], "password": "teste123"})
    print(k, v["user_id"], "delete", d.status_code, d.text[:80], "| relogin", chk.status_code)
