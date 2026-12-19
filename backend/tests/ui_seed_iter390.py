# Iter390 UI seed (on top of ui_setup_iter387_modelos.py office): lancs for cobrar UI + calculated cumprimento. Uso: setup | clean
import json, os, sys
from datetime import datetime, timedelta, timezone
import requests
from dotenv import load_dotenv, dotenv_values
from pymongo import MongoClient
load_dotenv("/app/frontend/.env")
e = dotenv_values("/app/backend/.env")
db = MongoClient(e["MONGO_URL"])[e["DB_NAME"]]
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
st = json.load(open("/tmp/iter387.json")); H = {"Authorization": f"Bearer {st['token']}", "X-Office-Id": st["office_id"]}
OUT = "/tmp/iter390_ui.json"
if sys.argv[1] == "setup":
    d = (datetime.now(timezone.utc) + timedelta(days=2)).date().isoformat()
    cli = db.office_clients.find_one({"office_id": st["office_id"]})["client_id"]
    mk = lambda desc, **b: requests.post(f"{API}/office/gestao/lancamentos", headers=H, json={"tipo": "receber", "descricao": desc, "valor": 250.0, "vencimento": d, **b}, timeout=30).json()["lanc_id"]
    ids = {"cli": mk("TEST_ui_com_cliente", client_id=cli), "sem": mk("TEST_ui_sem_cliente"), "cob": mk("TEST_ui_cobranca"), "pago": mk("TEST_ui_pago_auto", pago=True)}
    db.gestao_lanc.update_one({"lanc_id": ids["cob"]}, {"$set": {"cobranca": {"asaas_id": "pay_TEST", "forma": "PIX", "status": "PENDING", "copia_cola": "000201", "link": "https://example.com"}}})
    db.gestao_lanc.update_one({"lanc_id": ids["pago"]}, {"$set": {"baixa": "conta_digital"}})
    cid = requests.post(f"{API}/office/cumprimentos", headers=H, json={"titulo": "TEST_ui_cump"}, timeout=30).json()["cump_id"]
    ids["cump"] = cid
    json.dump(ids, open(OUT, "w")); print(ids)
else:
    ids = json.load(open(OUT))
    db.gestao_lanc.delete_many({"office_id": st["office_id"], "lanc_id": {"$in": [ids[k] for k in ("cli", "sem", "cob", "pago")]}})
    requests.delete(f"{API}/office/cumprimentos/{ids['cump']}", headers=H, timeout=30)
    db.cumprimentos.delete_many({"office_id": st["office_id"]})
    print("clean ok")
