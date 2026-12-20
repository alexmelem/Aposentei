# Iter413 UI: cenário madrugada do turno noturno (12x36 19:00-07:00 desde ontem; batidas ontem 19:00, 23:00 e hoje 00:00). setup | clean
import json
import os
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
S = json.load(open("/tmp/iter336.json"))
OID, OWNER = S["owner"]["office_id"], {"Authorization": f"Bearer {S['owner']['token']}"}
EID, FID, TZ = "TEST_ponto_emp", "TEST_ponto_f1", ZoneInfo("America/Sao_Paulo")
IDS = ["pb_TESTui413a", "pb_TESTui413b", "pb_TESTui413c"]

if sys.argv[1] == "setup":
    agora = datetime.now(TZ)
    ontem, hoje = (agora.date() - timedelta(days=1)).isoformat(), agora.date().isoformat()
    r = requests.put(f"{API}/folha/empresas/{EID}/funcionarios/{FID}/jornada", headers=OWNER,
                     json={"tipo": "ciclo", "entrada": "19:00", "saida": "07:00", "intervalo": 60, "trabalha": 1, "folga": 1, "inicio": ontem})
    print("jornada", r.status_code, r.json())
    r2 = requests.put(f"{API}/folha/empresas/{EID}/funcionarios/{FID}/jornada", headers=OWNER,
                      json={"tipo": "ciclo", "entrada": "07:00", "saida": "15:00", "intervalo": 60, "trabalha": 1, "folga": 1, "inicio": ontem})
    print("1x1 8h descricao:", r2.json().get("descricao"))
    requests.put(f"{API}/folha/empresas/{EID}/funcionarios/{FID}/jornada", headers=OWNER,
                 json={"tipo": "ciclo", "entrada": "19:00", "saida": "07:00", "intervalo": 60, "trabalha": 1, "folga": 1, "inicio": ontem})
    DB.ponto_batidas.delete_many({"batida_id": {"$in": IDS}})
    for bid, (d, h), n in zip(IDS, ((ontem, "19:00"), (ontem, "23:00"), (hoje, "00:00")), range(3)):
        DB.ponto_batidas.insert_one({"office_id": OID, "empresa_id": EID, "func_id": FID, "batida_id": bid, "data": d, "hora": h, "segundos": "00",
                                     "em": datetime.fromisoformat(f"{d}T{h}:00").replace(tzinfo=TZ), "nsr": 990100 + n,
                                     "tipo": ["entrada", "saída para almoço", "volta do almoço"][n], "codigo": "TEST"})
    t = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}).json()["session_token"]
    open("/tmp/iter413_func.txt", "w").write(t)
    g = requests.get(f"{API}/portal-funcionario/{FID}/ponto", params={"mes": hoje[:7]}, headers={"Authorization": f"Bearer {t}"}).json()
    print("atual", g["atual"], "proxima", g["proxima"])
else:
    DB.ponto_batidas.delete_many({"batida_id": {"$in": IDS}})
    DB.folha_funcionarios.update_one({"func_id": FID}, {"$unset": {"jornada": ""}})
    print("clean ok")
