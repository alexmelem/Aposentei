# Iteration 56 UI helper: create (or clean) a fresh TEST_ client for /plans and /cnis?apoio=1 UI checks
import sys
import requests
from test_iteration48_laudo_cancel_refund_fee_reminder import BASE, DB

EMAIL = "test_it56_ui@example.com"

if sys.argv[1:] == ["clean"]:
    u = DB.users.find_one({"email": EMAIL}, {"_id": 0, "user_id": 1})
    if u:
        uid = u["user_id"]
        for c in ("quizzes", "triages", "user_sessions", "adhesions", "gov_credentials", "cnis_support"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
        print("cleaned", uid)
else:
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": EMAIL, "password": "TEST_pass123", "name": "TEST_IT56 UI"}, timeout=30)
    if r.status_code != 200:
        r = requests.post(f"{BASE}/api/auth/login", json={"email": EMAIL, "password": "TEST_pass123"}, timeout=30)
    d = r.json()
    tok = d.get("token") or d.get("session_token")
    print(requests.post(f"{BASE}/api/me/private-ack", headers={"Authorization": f"Bearer {tok}"}, timeout=30).status_code)
    # retirement triage so /result shows result-cnis
    DB.triages.insert_one({"triage_id": "tri_TEST56ui", "user_id": d["user"]["user_id"], "answers": {"trabalhou_com_carteira": True},
                           "qa": [], "recommended_benefit": "aposentadoria_tempo", "ai_explanation": "TEST", "ai_result": {}, "created_at": __import__("datetime").datetime.now()})
    print("user", d["user"]["user_id"])
