# Iter 81: GET /api/adhesion tolerates a legacy adhesion doc (no adhesion_id/with_lawyer/installments/accepted)
import os, uuid
from datetime import datetime, timezone
import pytest, requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
B = (os.environ.get('EXPO_PUBLIC_BACKEND_URL') or [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0]).rstrip('/') + "/api"


@pytest.fixture(scope="module")
def user():
    t = uuid.uuid4().hex[:6]
    r = requests.post(f"{B}/auth/signup", json={"email": f"test_it81_{t}@example.com", "password": "TEST_pass123", "name": f"TEST81 {t}", "phone": "11987654321"}).json()
    uid, tok = r["user"]["user_id"], r["session_token"]
    yield uid, tok
    for c in ("adhesions", "notifications", "user_sessions"):
        db[c].delete_many({"user_id": uid})
    db.users.delete_one({"user_id": uid})


@pytest.mark.parametrize("doc", [
    {"price": 1200, "accepted_at": "now"},                                   # no adhesion_id/with_lawyer/installments/accepted
    {"accepted": True, "accepted_at": "now", "with_lawyer": None},           # with_lawyer null
])
def test_adhesion_legacy(user, doc):
    uid, tok = user
    db.adhesions.delete_many({"user_id": uid})
    d = {**doc, "user_id": uid, "accepted_at": datetime.now(timezone.utc)}
    db.adhesions.insert_one(d)
    r = requests.get(f"{B}/adhesion", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code in (200, 404), r.text
    if r.status_code == 200 and r.json():
        j = r.json()
        assert isinstance(j.get("with_lawyer"), bool)
        assert j.get("adhesion_id")
    print(r.status_code, r.text[:200])
