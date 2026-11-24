# Iteration 67: UI test setup — creates TEST promo code + 2 TEST users (with/without signup code), acks private modal, prints tokens.
import json
import os
import sys
import uuid

import requests

API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
adm = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30).json()["session_token"]
AH = {"Authorization": "Bearer " + adm}
code = f"TESTUI{uuid.uuid4().hex[:6].upper()}"
r = requests.post(f"{API}/admin/promo-codes", json={"code": code, "pct": 20}, headers=AH, timeout=30)
assert r.status_code == 200, r.text
out = {"code": code, "users": {}}
for tag, ref in (("withcode", code), ("nocode", None), ("nocode2", None)):
    body = {"email": f"TEST_it67ui_{tag}_{uuid.uuid4().hex[:5]}@exemplo.com", "password": "teste123", "name": f"TEST Iter67 {tag}", "phone": "(91) 98806-5060"}
    if ref:
        body["referral_code"] = ref
    s = requests.post(f"{API}/auth/signup", json=body, timeout=30).json()
    tok = s["session_token"]
    requests.post(f"{API}/me/private-ack", headers={"Authorization": "Bearer " + tok}, timeout=30)
    out["users"][tag] = {"token": tok, "user_id": s["user"]["user_id"]}
json.dump(out, open("/tmp/it67_ui.json", "w"))
print(json.dumps(out))
