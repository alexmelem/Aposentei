# Iteration 41: seed TEST_ users (signup + triage) for plan -> fill-data -> sign -> help flow
import json, os, sys, uuid, requests

BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
TRIAGE = {"idade": 66, "sexo": "F", "anos_contribuicao": 20, "trabalhou_com_carteira": True}
out = {}
for key in ["lawyer", "app", "adh"]:
    email = f"test_iter41_{key}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": f"TEST Iter Quarenta {key}"})
    r.raise_for_status()
    d = r.json()
    tok = d["session_token"]
    h = {"Authorization": f"Bearer {tok}"}
    t = requests.post(f"{BASE}/api/triage", json=TRIAGE, headers=h)
    print(key, email, r.status_code, t.status_code, t.json().get("recommended_benefit") if t.ok else t.text)
    out[key] = {"email": email, "token": tok, "user_id": d.get("user", {}).get("user_id")}
json.dump(out, open("/tmp/iter41_users.json", "w"), indent=1)
print(json.dumps({k: v["email"] for k, v in out.items()}))
