# Iteration 12: delete the UI TEST_ users created by seed_ui_users_iter12.py (by user_id, via admin DELETE)
import json, requests
from pathlib import Path
BASE = [l.split("=", 1)[1].strip() for l in Path("/app/frontend/.env").read_text().splitlines() if l.startswith("EXPO_PUBLIC_BACKEND_URL=")][0].rstrip("/")
tok = requests.post(f"{BASE}/api/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}).json()["session_token"]
for tag, u in json.loads(Path("/tmp/ui12_users.json").read_text()).items():
    print(tag, requests.delete(f"{BASE}/api/admin/clients/{u['user_id']}", headers={"Authorization": f"Bearer {tok}"}).status_code)
