# Iteration 9: create TEST_ users for UI path-choice tests (ids saved for cleanup)
import json, uuid, requests
from pathlib import Path
BASE = [l.split("=",1)[1].strip() for l in Path("/app/frontend/.env").read_text().splitlines() if l.startswith("EXPO_PUBLIC_BACKEND_URL=")][0].rstrip("/")
out = []
for i in range(2):
    email = f"test_ui9_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_UI9"}, timeout=30)
    d = r.json(); out.append({"email": email, "user_id": d["user"]["user_id"]})
Path("/tmp/ui9_users.json").write_text(json.dumps(out)); print(out)
