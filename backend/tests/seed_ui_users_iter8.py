# Iteration 8: seed TEST_ users for UI (A: new, B: triage only) - prints creds/user_ids
import uuid, json, requests
from pathlib import Path

BASE = [l.split("=", 1)[1].strip() for l in Path("/app/frontend/.env").read_text().splitlines() if l.startswith("EXPO_PUBLIC_BACKEND_URL=")][0].rstrip("/")
out = {}
for k in ("A", "B"):
    email = f"test_ui8{k.lower()}_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": f"TEST_UI8{k}"}, timeout=30).json()
    tok = d["session_token"]
    if k == "B":
        requests.post(f"{BASE}/api/triage", headers={"Authorization": f"Bearer {tok}"}, json={"tem_doenca_ou_acidente": True, "idade": 40, "sexo": "F"}, timeout=30)
    out[k] = {"email": email, "user_id": d["user"]["user_id"]}
print(json.dumps(out))
Path("/tmp/iter8_users.json").write_text(json.dumps(out))
