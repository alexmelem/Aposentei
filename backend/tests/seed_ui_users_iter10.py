# Iteration 10: create TEST_ users for UI fixed-price tests (A guiado no bills, B guiado billed+upgraded billed, C juridico billed, D no adhesion deferido)
import json, uuid, requests
from pathlib import Path
BASE = [l.split("=", 1)[1].strip() for l in Path("/app/frontend/.env").read_text().splitlines() if l.startswith("EXPO_PUBLIC_BACKEND_URL=")][0].rstrip("/")
adm = requests.post(f"{BASE}/api/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}).json()["session_token"]
H = {"Authorization": f"Bearer {adm}"}
out = {}
def mk(tag):
    email = f"test_ui10{tag}_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": f"TEST_UI10{tag}"}).json()
    out[tag] = {"email": email, "user_id": d["user"]["user_id"]}
    return d["session_token"], d["user"]["user_id"]
def adh(t, law):
    return requests.post(f"{BASE}/api/adhesion", headers={"Authorization": f"Bearer {t}"}, json={"with_lawyer": law, "accepted": True, "authorize_discount": True}).json()
ta, ua = mk("A"); adh(ta, False)
tb, ub = mk("B"); adh(tb, False)
requests.post(f"{BASE}/api/admin/clients/{ub}/case-update", headers=H, json={"status": "deferido"})
print("B bill1", requests.post(f"{BASE}/api/admin/clients/{ub}/cobrar", headers=H).status_code)
adh(tb, True)
print("B bill2", requests.post(f"{BASE}/api/admin/clients/{ub}/cobrar", headers=H).status_code)
tc, uc = mk("C"); adh(tc, True)
requests.post(f"{BASE}/api/admin/clients/{uc}/case-update", headers=H, json={"status": "deferido"})
print("C bill", requests.post(f"{BASE}/api/admin/clients/{uc}/cobrar", headers=H).status_code)
td, ud = mk("D"); adh(td, False)
Path("/tmp/ui10_users.json").write_text(json.dumps(out)); print(json.dumps(out))
