# Iteration 11: TEST_ users for UI: N=no triage, P=positive quiz triage no adhesion, G=triage+guiado adhesion no gov, Q=contact complete for live quiz
import json, uuid, requests
from datetime import datetime, timezone
from pathlib import Path
from pymongo import MongoClient
BASE = [l.split("=", 1)[1].strip() for l in Path("/app/frontend/.env").read_text().splitlines() if l.startswith("EXPO_PUBLIC_BACKEND_URL=")][0].rstrip("/")
env = {l.split("=", 1)[0]: l.split("=", 1)[1].strip().strip('"') for l in Path("/app/backend/.env").read_text().splitlines() if "=" in l}
db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
CONTACT = {"whatsapp": "11999990000", "cep": "01001000", "logradouro": "Praça da Sé", "numero": "1", "bairro": "Sé", "cidade": "São Paulo", "uf": "SP"}
out = {}


def mk(tag):
    email = f"test_ui11{tag.lower()}_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": f"TEST_UI11{tag}"}).json()
    uid = d["user"]["user_id"]
    db.users.update_one({"user_id": uid}, {"$set": CONTACT})
    out[tag] = {"email": email, "user_id": uid}
    return d["session_token"], uid


def quiz_triage(uid):
    db.triages.insert_one({"triage_id": f"tri_{uuid.uuid4().hex[:12]}", "user_id": uid, "answers": {"quiz_id": "qz_test"},
                           "qa": [{"q": "Você tem alguma doença que impede de trabalhar?", "a": "Sim"}, {"q": "Você tem laudo médico?", "a": "Sim"}],
                           "recommended_benefit": "auxilio_doenca", "ai_explanation": "TEST_ Você tem doença com laudo e contribuiu, então pode ter direito.",
                           "ai_result": {"benefit_name": "Auxílio-doença"}, "created_at": datetime.now(timezone.utc)})


mk("N")
_, up = mk("P"); quiz_triage(up)
tg, ug = mk("G"); quiz_triage(ug)
print("adh G", requests.post(f"{BASE}/api/adhesion", headers={"Authorization": f"Bearer {tg}"}, json={"with_lawyer": False, "accepted": True, "authorize_discount": True}).status_code)
mk("Q")
Path("/tmp/ui11_users.json").write_text(json.dumps(out)); print(json.dumps(out))
