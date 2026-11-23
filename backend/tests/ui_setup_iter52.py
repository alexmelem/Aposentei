# UI data for iteration 52 (forgot password). Usage: python ui_setup_iter52.py setup|cleanup
import sys, json, uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
import bcrypt
import requests
from pymongo import MongoClient

ENV = dict(l.split("=", 1) for l in Path("/app/backend/.env").read_text().splitlines() if "=" in l)
FENV = dict(l.split("=", 1) for l in Path("/app/frontend/.env").read_text().splitlines() if "=" in l)
BASE = FENV["EXPO_PUBLIC_BACKEND_URL"].strip('"').rstrip("/")
DB = MongoClient(ENV["MONGO_URL"].strip('"'))[ENV["DB_NAME"].strip('"')]
STATE = Path("/tmp/ui52.json")

cmd = sys.argv[1]
if cmd == "setup":
    em = f"test_ui52_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": em, "password": "TEST_old123", "name": "TEST_UI52"}, timeout=30)
    r.raise_for_status()
    uid = r.json()["user"]["user_id"]
    now = datetime.now(timezone.utc)
    DB.password_resets.insert_one({"email": em, "user_id": uid, "code_hash": bcrypt.hashpw(b"246810", bcrypt.gensalt()).decode(), "attempts": 0, "used": False,
                                   "created_at": now + timedelta(minutes=5), "expires_at": now + timedelta(minutes=15), "TEST": True})
    st = {"email": em, "user_id": uid}
    STATE.write_text(json.dumps(st))
    print(json.dumps(st))
elif cmd == "cleanup":
    st = json.loads(STATE.read_text())
    print(DB.password_resets.delete_many({"email": st["email"]}).deleted_count, DB.users.delete_one({"user_id": st["user_id"]}).deleted_count,
          DB.user_sessions.delete_many({"user_id": st["user_id"]}).deleted_count)
