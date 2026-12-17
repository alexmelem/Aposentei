# Iter376 UI: planta/remove cliente Integra Contador com procuração ativa no escritório contábil do ui_setup_iter375. Uso: plant | clean | ids
import json
import os
import sys
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
d = json.load(open("/tmp/iter375.json"))
VID = "vinc_TEST_i376"

if sys.argv[1] == "plant":
    db.integra_vinculados.insert_one({"vinc_id": VID, "office_id": d["contabil"]["office_id"], "nome": "TEST_i376 Cliente IC", "documento": "11222333000181",
                                      "removido_em": None, "procuracao": {"status": "ativa"}, "created_at": datetime.now(timezone.utc)})
    print("plant ok")
elif sys.argv[1] == "ids":
    H = {"Authorization": f"Bearer {d['contabil']['token']}"}
    c = requests.get(f"{API}/office/integracoes/catalogo", headers=H, timeout=30).json()
    for i in c["integracoes"]:
        print(i["id"], len(i["servicos"]), [x["id"] for x in i["servicos"] if any(k in x["id"].lower() for k in ("cep", "pgdasd_das", "s2200", "guia"))][:6])
else:
    print(db.integra_vinculados.delete_one({"vinc_id": VID}).deleted_count)
