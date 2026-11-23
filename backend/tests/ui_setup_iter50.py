# UI data for iteration 50 (repasses aos advogados). Usage: python ui_setup_iter50.py setup|cleanup
import sys, json, uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from pymongo import MongoClient

ENV = dict(l.split("=", 1) for l in Path("/app/backend/.env").read_text().splitlines() if "=" in l)
DB = MongoClient(ENV["MONGO_URL"].strip('"'))[ENV["DB_NAME"].strip('"')]
STATE = Path("/tmp/ui50.json")


def lawyer(name, pix):
    lid = f"lw_TEST_{uuid.uuid4().hex[:6]}"
    DB.lawyers.insert_one({"lawyer_id": lid, "name": name, "email": f"test_{lid}@example.com", "specialty": "Previdenciário", "oab": "SP TEST", "bio": "", "rating": 5.0,
                           "reviews_count": 0, "photo_url": "https://images.unsplash.com/photo-1589829545856-d10d557cf95f?w=400", "price_consultation": 0.0,
                           "meeting_fee": 150.0, "success_pct": 10.0, "pix_key": pix, "pix_key_type": "CPF"})
    return lid


def payout(lid, lname, kind, value, base, status="a_pagar", days=0):
    pid = f"lpo_TEST_{uuid.uuid4().hex[:6]}"
    now = datetime.now(timezone.utc) - timedelta(days=days)
    DB.lawyer_payouts.insert_one({"payout_id": pid, "lawyer_id": lid, "lawyer_name": lname, "kind": kind, "ref": f"TEST_{pid}", "user_id": None, "client_name": "TEST_Cliente UI",
                                  "label": "Reunião realizada" if kind == "reuniao" else "Parcela 1 do plano — 10%", "base_value": base, "value": value, "status": status,
                                  "created_at": now, **({"paid_at": now} if status == "pago" else {})})
    return pid


cmd = sys.argv[1]
if cmd == "setup":
    a = lawyer("TEST_Adv ComPix", "52998224725")
    b = lawyer("TEST_Adv SemPix", "")
    st = {"lawyers": [a, b], "payouts": {
        "a_reuniao": payout(a, "TEST_Adv ComPix", "reuniao", 150.0, 150.0),
        "a_pct": payout(a, "TEST_Adv ComPix", "percentual", 50.0, 500.0),
        "b_reuniao": payout(b, "TEST_Adv SemPix", "reuniao", 150.0, 150.0),
        "a_paid": payout(a, "TEST_Adv ComPix", "reuniao", 150.0, 150.0, status="pago", days=3)}}
    STATE.write_text(json.dumps(st))
    print(json.dumps(st))
elif cmd == "cleanup":
    st = json.loads(STATE.read_text())
    for p in st["payouts"].values():
        DB.lawyer_payouts.delete_one({"payout_id": p})
    for l in st["lawyers"]:
        DB.lawyer_payouts.delete_many({"lawyer_id": l})
        DB.lawyers.delete_one({"lawyer_id": l})
    print("cleaned")
