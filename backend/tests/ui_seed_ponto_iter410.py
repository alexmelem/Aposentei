# Iter410 UI seed: batidas divergentes em dez/2026 para TEST_ponto_f1 (rode ui_setup_iter336_apoio + ui_seed_ponto setup antes). Uso: setup | clean
import json, os, sys, uuid
from datetime import datetime
from zoneinfo import ZoneInfo
from pymongo import MongoClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
TZ = ZoneInfo("America/Sao_Paulo")
FID, EID = "TEST_ponto_f1", "TEST_ponto_emp"
M = {"2026-12-01": ["08:00", "12:00", "13:00", "18:00"], "2026-12-02": ["08:30", "12:00", "13:00", "17:00"], "2026-12-03": ["08:00", "12:00", "13:00"],
     "2026-12-04": ["08:00", "12:00", "12:30", "17:30"], "2026-12-07": ["08:05", "12:00", "13:00", "17:00"]}
if sys.argv[1] == "setup":
    oid = json.load(open("/tmp/iter336.json"))["owner"]["office_id"]
    n = 800000
    for d, hs in M.items():
        for h in hs:
            n += 1
            db.ponto_batidas.insert_one({"office_id": oid, "empresa_id": EID, "func_id": FID, "batida_id": f"pb_TESTui{uuid.uuid4().hex[:8]}", "data": d, "hora": h,
                                         "em": datetime.fromisoformat(f"{d}T{h}:00").replace(tzinfo=TZ), "nsr": n, "tipo": "x"})
    db.folha_empresas.update_one({"empresa_id": EID}, {"$set": {"ponto": {"lat": -23.55, "lng": -46.63, "raio_m": 200, "endereco": "TEST_Rua A, 1", "tolerancia_min": 10, "banco_horas": False}}})
    print("seeded")
else:
    db.ponto_dias.delete_many({"func_id": FID}); db.ponto_banco.delete_many({"func_id": FID}); db.ponto_ajustes.delete_many({"func_id": FID})
    print("cleaned")
