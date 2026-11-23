# UI data for iteration 49 (extra orders on top of ui_setup_iter48). Usage: python ui_setup_iter49.py setup|show|cleanup
import sys, json, subprocess, uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from pymongo import MongoClient

ENV = dict(l.split("=", 1) for l in Path("/app/backend/.env").read_text().splitlines() if "=" in l)
DB = MongoClient(ENV["MONGO_URL"].strip('"'))[ENV["DB_NAME"].strip('"')]
STATE = Path("/tmp/ui49.json")
BRT = ZoneInfo("America/Sao_Paulo")
HERE = Path(__file__).parent


def order(uid, name, when, status="agendado"):
    oid = f"ld_TEST_ui49{uuid.uuid4().hex[:4]}"
    DB.laudo_orders.insert_one({"order_id": oid, "user_id": uid, "client_name": name, "doctor_id": "dr_c51d8b2a49", "doctor_name": "Dr. Teste Médico", "price": 150.0,
                                "doctor_fee": 100.0, "asaas_payment_id": f"demo_TEST_{oid}", "invoice_url": None, "status": status,
                                "scheduled_at": when, "google_event_id": None, "created_at": datetime.now(timezone.utc)})
    return oid


cmd = sys.argv[1]
if cmd == "setup":
    out = json.loads(subprocess.check_output([sys.executable, str(HERE / "ui_setup_iter48.py"), "setup"]).decode().strip().splitlines()[-1])
    ub = out["b"]["uid"]
    t = datetime.now(BRT).date()

    def at(days, h):
        d = t + timedelta(days=days)
        return datetime(d.year, d.month, d.day, h, 0, tzinfo=BRT).astimezone(timezone.utc)
    out["extra"] = {"refunded_dated": order(ub, "TEST_UiRefunded Souza", at(20, 9), "reembolsado"), "expired": order(ub, "TEST_UiExpired Souza", None, "expirado"),
                    "late": order(ub, "TEST_UiLate Souza", at(25, 15)), "early": order(ub, "TEST_UiEarly Souza", at(3, 10))}
    STATE.write_text(json.dumps(out))
    print(json.dumps(out))
elif cmd == "show":
    st = json.loads(STATE.read_text())
    for k, oid in list(st["extra"].items()) + [("a", st["a"]["order"]), ("b", st["b"]["order"])]:
        print(k, oid, DB.laudo_orders.find_one({"order_id": oid}, {"_id": 0, "status": 1, "scheduled_at": 1, "cancelled_by": 1}))
elif cmd == "cleanup":
    st = json.loads(STATE.read_text())
    for oid in st["extra"].values():
        DB.laudo_orders.delete_one({"order_id": oid})
    print(subprocess.check_output([sys.executable, str(HERE / "ui_setup_iter48.py"), "cleanup"]).decode())
