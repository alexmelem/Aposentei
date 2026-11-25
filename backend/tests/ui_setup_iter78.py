# UI setup/cleanup iter 78: cliente TEST do Plano Jurídico com advogado lw_carlos_mendes + msg antiga (SLA/late). Uso: python ui_setup_iter78.py setup|cleanup
import json, re, sys, uuid
from datetime import datetime, timedelta, timezone
import requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
B = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0].rstrip('/') + "/api"
F = "/tmp/ui78.json"

if sys.argv[1] == "setup":
    t = uuid.uuid4().hex[:6]
    email = f"test_ui78_{t}@example.com"
    p = requests.post(f"{B}/auth/signup", json={"email": email, "password": "TEST_pass123", "name": f"TEST78ui{t} Cliente", "phone": "11987654321"}).json()
    uid = p["user"]["user_id"]
    now = datetime.now(timezone.utc)
    db.users.update_one({"user_id": uid}, {"$set": {"cpf": "11144477735", "private_app_ack_at": now, "terms_ack_at": now, "legal_terms_at": now}})
    db.adhesions.insert_one({"adhesion_id": f"adh_ui78{t}", "user_id": uid, "with_lawyer": True, "rescinded_at": None, "accepted_at": now, "installments": 12, "accepted": True, "price": 0})
    a = requests.post(f"{B}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}).json()["session_token"]
    print(requests.post(f"{B}/admin/clients/{uid}/legal-lawyer", json={"lawyer_id": "lw_carlos_mendes"}, headers={"Authorization": f"Bearer {a}"}).status_code)
    old = now - timedelta(hours=30)
    db.legal_messages.update_many({"user_id": uid, "sender": "sistema"}, {"$set": {"created_at": old - timedelta(hours=1)}})
    db.legal_messages.insert_one({"msg_id": f"lm_ui78{t}", "user_id": uid, "lawyer_id": "lw_carlos_mendes", "sender": "paciente", "sender_name": "TEST78", "text": "TEST_ preciso de ajuda", "created_at": old})
    json.dump({"uid": uid, "email": email, "pw": "TEST_pass123", "first": f"TEST78ui{t}"}, open(F, "w"))
    print(uid, email)
else:
    d = json.load(open(F))
    u = d["uid"]
    evs = [a["google_event_id"] for a in db.appointments.find({"user_id": u, "google_event_id": {"$ne": None}})]
    if evs:
        import asyncio
        sys.path.insert(0, "/app/backend")
        import server  # noqa
        g = asyncio.new_event_loop().run_until_complete(server._google_settings())
        svc = server._calendar_service(g["refresh_token"])
        for e in evs:
            try:
                svc.events().delete(calendarId="primary", eventId=e, sendUpdates="none").execute()
                print("gcal deleted", e)
            except Exception as ex:  # 404/410: já apagado (ex.: cancelamento)
                print("gcal skip", e, str(ex)[:60])
    for c in ("adhesions", "legal_messages", "legal_meetings", "support_messages", "notifications", "user_sessions", "appointments", "documents", "triages"):
        db[c].delete_many({"user_id": u})
    db.users.delete_one({"user_id": u})
    admins = [a["user_id"] for a in db.users.find({"role": "admin"}, {"user_id": 1})]
    db.notifications.delete_many({"user_id": {"$in": admins}, "body": {"$regex": re.escape(d["email"])}})
    lw = (db.lawyers.find_one({"lawyer_id": "lw_carlos_mendes"}) or {}).get("user_id")
    db.notifications.delete_many({"user_id": lw, "body": {"$regex": re.escape(d["first"])}})
    print("cleaned", u)
