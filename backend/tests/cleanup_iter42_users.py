# Iteration 42 cleanup: delete only the TEST_ UI user created in this run (by user_id), verify backend-test users gone.
import os, sys, requests
B = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
r = requests.post(f"{B}/api/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"})
h = {"Authorization": "Bearer " + r.json()["session_token"]}
for email in sys.argv[1:]:
    lr = requests.post(f"{B}/api/auth/login", json={"email": email, "password": "teste123"})
    if lr.status_code != 200:
        print(email, "already gone", lr.status_code); continue
    uid = lr.json()["user"]["user_id"]
    d = requests.delete(f"{B}/api/admin/clients/{uid}", headers=h)
    chk = requests.post(f"{B}/api/auth/login", json={"email": email, "password": "teste123"})
    print(email, uid, "delete", d.status_code, "| relogin", chk.status_code)
