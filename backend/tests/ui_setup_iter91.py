# Iteração 91: consentimento com selfie real (IA) para um cliente TEST_, e mural depois do consentimento. "clean" remove só o que foi criado (por id).
import json, sys, uuid, requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
B = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0].rstrip('/') + "/api"
SNAP = "/tmp/iter91_snap.json"

if sys.argv[1] == "create":
    tag = uuid.uuid4().hex[:6]
    email = f"test_iter91_{tag}@example.com"
    r = requests.post(f"{B}/auth/signup", json={"name": f"TEST91 Cliente {tag}", "email": email, "phone": "91988880000", "password": "TEST_senha91", "accept_terms": True}, timeout=30)
    print("signup", r.status_code)
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    uid = r.json()["user"]["user_id"]
    print("consent status", requests.get(f"{B}/consent/pro", headers=h).json()["accepted"])
    m = requests.post(f"{B}/mural", headers=h, json={"area": "juridico", "text": "TEST_ preciso de ajuda iter91"})
    print("mural before consent", m.status_code, m.text[:80])
    n = requests.post(f"{B}/consent/pro", headers=h, files={"photo": ("n.jpg", open("/tmp/noface.jpg", "rb"), "image/jpeg")}, timeout=90)
    print("noface", n.status_code, n.text[:160])
    f = requests.post(f"{B}/consent/pro", headers=h, files={"photo": ("f.jpg", open("/tmp/face.jpg", "rb"), "image/jpeg")}, timeout=90)
    print("face", f.status_code, f.text[:200])
    c = db.consents.find_one({"user_id": uid, "kind": "usuario_profissional"}, {"_id": 0, "ip": 1, "at": 1, "photo_path": 1, "text_hash": 1})
    print("consent record", c)
    print("consent status after", requests.get(f"{B}/consent/pro", headers=h).json()["accepted"])
    m = requests.post(f"{B}/mural", headers=h, json={"area": "juridico", "text": "TEST_ preciso de ajuda iter91"})
    print("mural after consent", m.status_code, m.text[:120])
    json.dump({"uid": uid, "email": email, "post": m.json().get("post_id") if m.status_code == 200 else None}, open(SNAP, "w"))
else:
    s = json.load(open(SNAP))
    if s.get("post"):
        db.mural_posts.delete_one({"post_id": s["post"]})
    db.consents.delete_many({"user_id": s["uid"]})
    db.notifications.delete_many({"user_id": s["uid"]})
    db.users.delete_one({"user_id": s["uid"]})
    for l in sys.argv[2:]:  # ids de profissionais TEST criados pela UI
        u = db.users.find_one({"lawyer_id": l}) or db.users.find_one({"doctor_id": l})
        db.lawyers.delete_one({"lawyer_id": l}); db.doctors.delete_one({"doctor_id": l})
        if u:
            db.consents.delete_many({"user_id": u["user_id"]}); db.notifications.delete_many({"user_id": u["user_id"]}); db.users.delete_one({"user_id": u["user_id"]})
    print("cleaned", s)
