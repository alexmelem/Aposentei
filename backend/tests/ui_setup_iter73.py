# Iter 73 UI data: paciente TEST + 2º médico TEST + pedido pago (vencido) com o médico de teste. Uso: python ui_setup_iter73.py setup|cleanup
import json, sys, uuid
from datetime import datetime, timedelta, timezone
import requests
from pymongo import MongoClient

env = {l.split('=', 1)[0]: l.split('=', 1)[1].strip().strip('"') for l in open('/app/backend/.env') if '=' in l}
db = MongoClient(env['MONGO_URL'])[env['DB_NAME']]
B = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0] + '/api'
F = "/tmp/ui_iter73.json"

if sys.argv[1] == "setup":
    t = uuid.uuid4().hex[:6]
    now = datetime.now(timezone.utc)
    adm = requests.post(f"{B}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}).json()["session_token"]
    pem = f"test_it73ui_{t}@example.com"
    p = requests.post(f"{B}/auth/signup", json={"email": pem, "password": "TEST_pass123", "name": "TEST_IT73 Paciente UI", "phone": "11987654321"}).json()
    uid = p["user"]["user_id"]
    db.users.update_one({"user_id": uid}, {"$set": {"private_app_ack_at": now, "terms_ack_at": now, "terms_ack_version": "2026-06"}})
    d2 = requests.post(f"{B}/admin/doctors", headers={"Authorization": f"Bearer {adm}"}, json={"name": "TEST_IT73 Dra UI", "crm": "TEST-777-SP", "email": f"test_it73uid_{t}@example.com", "password": "TEST_pass123", "fee": 90}).json()
    d1 = db.doctors.find_one({"email": "medico@aposentei.com"}, {"_id": 0})
    oid = f"ld_test73ui{t}"
    db.laudo_orders.insert_one({"order_id": oid, "user_id": uid, "client_name": "TEST_IT73 Paciente UI", "doctor_id": d1["doctor_id"], "doctor_name": d1["name"], "price": 150, "doctor_fee": 100,
                                "status": "pago", "created_at": now - timedelta(days=6), "paid_at": now - timedelta(days=6), "chat_opened_at": now - timedelta(days=6), "deadline_at": now - timedelta(days=2)})
    json.dump({"uid": uid, "pem": pem, "d2": d2["doctor_id"], "d2_uid": d2["user_id"], "d2_email": d2["email"], "oid": oid}, open(F, "w"))
    print(json.load(open(F)))
else:
    s = json.load(open(F))
    db.med_messages.delete_many({"order_id": s["oid"]})
    db.laudo_orders.delete_one({"order_id": s["oid"]})
    db.audit_log.delete_many({"order_id": s["oid"]})
    db.notifications.delete_many({"user_id": {"$in": [s["uid"], s["d2_uid"]]}})
    db.doctors.delete_one({"doctor_id": s["d2"]})
    db.users.delete_many({"user_id": {"$in": [s["uid"], s["d2_uid"]]}})
    print("cleaned", s)
