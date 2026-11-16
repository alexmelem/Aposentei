# Iteration 11: dry-run listing users who would receive a nudge (no writes)
from datetime import datetime, timedelta, timezone
from pathlib import Path
from pymongo import MongoClient, DESCENDING


def _env(key):
    for line in Path("/app/backend/.env").read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')


db = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]
now = datetime.now(timezone.utc)
elig = []
for u in db.users.find({"role": {"$ne": "admin"}}, {"_id": 0, "user_id": 1, "email": 1, "nudge_count": 1, "nudge_at": 1, "nudge_off": 1}):
    if (u.get("nudge_count") or 0) >= 3 or u.get("nudge_off"):
        continue
    last = u.get("nudge_at")
    if last and last.replace(tzinfo=timezone.utc) > now - timedelta(days=4):
        continue
    t = db.triages.find_one({"user_id": u["user_id"]}, sort=[("created_at", DESCENDING)])
    if not t or not t.get("recommended_benefit") or t["created_at"].replace(tzinfo=timezone.utc) > now - timedelta(days=2):
        continue
    if db.adhesions.find_one({"user_id": u["user_id"]}):
        continue
    elig.append(u["email"])
print("users total:", db.users.count_documents({}), "eligible now:", len(elig), elig[:20])
