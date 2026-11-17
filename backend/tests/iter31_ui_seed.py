# Iteration 31 UI helper: create/delete TEST_ users (with_lawyer adhesion, self adhesion, no adhesion)
import os, sys, json, uuid, requests
from dotenv import load_dotenv
load_dotenv("/app/frontend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
F = "/tmp/iter31_ui.json"

if sys.argv[1] == "create":
    out = {}
    for tag, wl in (("law", True), ("app", False), ("fresh", None)):
        email = f"test_iter31ui_{tag}_{uuid.uuid4().hex[:6]}@example.com"
        d = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Teste123!", "name": f"TEST_Iter31UI {tag}"}).json()
        h = {"Authorization": f"Bearer {d['session_token']}"}
        if wl is not None:
            r = requests.post(f"{API}/adhesion", headers=h, json={"with_lawyer": wl, "accepted": True, "authorize_discount": True})
            assert r.status_code == 200, r.text
        out[tag] = {"email": email, "uid": d["user"]["user_id"]}
    json.dump(out, open(F, "w"))
    print(json.dumps(out))
else:
    out = json.load(open(F))
    t = requests.post(f"{API}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"}).json()["session_token"]
    for v in out.values():
        print(v["email"], requests.delete(f"{API}/admin/clients/{v['uid']}", headers={"Authorization": f"Bearer {t}"}).status_code)
