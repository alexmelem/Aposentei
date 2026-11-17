# Iteration 19 seed/cleanup: TEST_ user with one completed quiz (so /analysis shows a result) for UI "nova análise" test
import os, sys, uuid, json, requests
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
STATE = "/tmp/iter19_ui_user.json"


def h(t):
    return {"Authorization": f"Bearer {t}"}


if sys.argv[1] == "seed":
    email = f"test_iter19ui_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Teste123!", "name": "TEST_Iter19UI"}).json()
    tok = d["session_token"]
    r = requests.post(f"{API}/ai/quiz/start", headers=h(tok), timeout=120).json()
    qid, step, n = r["quiz_id"], r["step"], 0
    while step.get("tipo") != "resultado" and n < 16:
        a = "pular_foto" if step.get("tipo") == "foto" else "sim"
        step = requests.post(f"{API}/ai/quiz/{qid}/answer", headers=h(tok), json={"answer": a}, timeout=120).json()["step"]
        n += 1
    json.dump({"email": email, "user_id": d["user"]["user_id"]}, open(STATE, "w"))
    print("seeded", email, step.get("benefit_name"))
else:
    s = json.load(open(STATE))
    at = requests.post(f"{API}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"}).json()["session_token"]
    print("cleanup", s["email"], requests.delete(f"{API}/admin/clients/{s['user_id']}", headers=h(at)).status_code)
