# Iteração 119: confere qual IP o backend grava para o visitante (sem / com X-Forwarded-For forjado); limpa por quiz_id
import sys
from datetime import datetime, timezone
import requests
from pymongo import MongoClient


def _env(path, k):
    for line in open(path):
        if line.startswith(k + "="):
            return line.split("=", 1)[1].strip().strip('"')


API = _env("/app/frontend/.env", "EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
db = MongoClient(_env("/app/backend/.env", "MONGO_URL"))[_env("/app/backend/.env", "DB_NAME")]
real = requests.get("https://api.ipify.org", timeout=10).text.strip()
print("now", datetime.now(timezone.utc), "public ip", real)
n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
for hdr in [{}] * n + [{"X-Forwarded-For": "9.9.9.9"}, {"X-Forwarded-For": "9.9.9.9, 8.8.8.8, 7.7.7.7"}]:
    r = requests.post(f"{API}/ai/quiz/start", json={}, headers=hdr, timeout=90)
    if r.status_code != 200:
        print(hdr, r.status_code, r.text[:200])
        continue
    qid = r.json()["quiz_id"]
    doc = db.quizzes.find_one({"quiz_id": qid}, {"_id": 0, "guest_ip": 1})
    print(hdr, "guest_ip=", doc["guest_ip"], "match_real=", doc["guest_ip"] == real)
    db.quizzes.delete_one({"quiz_id": qid})
