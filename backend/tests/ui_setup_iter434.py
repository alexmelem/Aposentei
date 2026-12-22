# iter434 UI setup: lançamentos TEST_ do cliente demo (2 abertos + 1 pago pix) no espaço Jurídico demo; `clean` apaga só os criados (+ quitações deles)
import json
import os
import sys
from datetime import date, timedelta

import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
API = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
CID = "oc_demo_escritorio"
if sys.argv[1:] == ["setup"]:
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "529.982.247-25", "senha": "Revisao2026"}, timeout=30).json()
    H = {"Authorization": f"Bearer {r['session_token']}"}
    print(requests.post(f"{API}/espacos/ativo", json={"office_id": "of_demo_escritorio"}, headers=H, timeout=30).status_code)
    hoje = date.today()
    ids = []
    for desc, val, venc, pago, forma in [("TEST_ui_honorario_atrasado", 150, hoje - timedelta(days=4), False, ""),
                                         ("TEST_ui_mensalidade_aberta", 80, hoje + timedelta(days=15), False, ""),
                                         ("TEST_ui_pago_pix", 60, hoje, True, "pix")]:
        j = requests.post(f"{API}/office/gestao/lancamentos", headers=H, timeout=30, json={"tipo": "receber", "descricao": desc, "valor": val, "vencimento": venc.isoformat(),
                                                                                         "client_id": CID, "pago": pago, "forma": forma}).json()
        ids.append(j["lanc_id"])
    out = {"token": r["session_token"], "ids": ids}
    json.dump(out, open("/tmp/iter434.json", "w"))
    print(out)
else:
    d = json.load(open("/tmp/iter434.json"))
    load_dotenv('/app/backend/.env')
    from pymongo import MongoClient
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    print(db.gestao_lanc.delete_many({"office_id": "of_demo_escritorio", "lanc_id": {"$in": d["ids"]}}).deleted_count,
          db.office_quitacoes.delete_many({"office_id": "of_demo_escritorio", "lanc_ids": {"$in": d["ids"]}}).deleted_count)
