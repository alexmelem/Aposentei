# Iteration 12: TEST_ users for UI: A=triage no plan (do guided adhesion via UI), N=no plan, M=juridico + meeting, D=to delete via admin UI
import json, uuid, requests
from datetime import datetime, timezone
from pathlib import Path
from pymongo import MongoClient
BASE = [l.split("=", 1)[1].strip() for l in Path("/app/frontend/.env").read_text().splitlines() if l.startswith("EXPO_PUBLIC_BACKEND_URL=")][0].rstrip("/")
env = {l.split("=", 1)[0]: l.split("=", 1)[1].strip().strip('"') for l in Path("/app/backend/.env").read_text().splitlines() if "=" in l}
db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
CONTACT = {"whatsapp": "11999990000", "cep": "01001000", "logradouro": "Praça da Sé", "numero": "1", "bairro": "Sé", "cidade": "São Paulo", "uf": "SP", "cpf": "52998224725"}
out = {}


def mk(tag, triage=True, plan=None):
    email = f"test_ui12{tag.lower()}_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": f"TEST_UI12{tag} Silva"}).json()
    uid, tok = d["user"]["user_id"], d["session_token"]
    db.users.update_one({"user_id": uid}, {"$set": CONTACT})
    if triage:
        db.triages.insert_one({"triage_id": f"tri_{uuid.uuid4().hex[:12]}", "user_id": uid, "answers": {"quiz_id": "qz_test"}, "qa": [],
                               "recommended_benefit": "auxilio_doenca", "ai_explanation": "TEST_", "created_at": datetime.now(timezone.utc)})
    if plan is not None:
        requests.post(f"{BASE}/api/adhesion", headers={"Authorization": f"Bearer {tok}"}, json={"with_lawyer": plan, "accepted": True, "authorize_discount": True})
    out[tag] = {"email": email, "user_id": uid}
    return tok, uid


mk("A")
mk("N", triage=False)
tm, _ = mk("M", plan=True)
slots = requests.get(f"{BASE}/api/slots", headers={"Authorization": f"Bearer {tm}"}).json()
start = [s for d in slots for s in d["slots"]][0]["start"]
r = requests.post(f"{BASE}/api/help-requests", headers={"Authorization": f"Bearer {tm}"}, json={"step": "TEST_calendario", "slot_start": start})
out["M"]["slot"] = start; out["M"]["appointment_id"] = r.json().get("appointment_id")
mk("D", plan=False)
Path("/tmp/ui12_users.json").write_text(json.dumps(out)); print(json.dumps(out))
