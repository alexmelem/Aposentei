# Iter269: revisão do consumidor só vira "erro" (interrompida) depois de 12 min processando; /simulacao/consumidor/ultima devolve a leitura salva.
# Requer a conta TEST criada por ui_setup_iter269.py (lê o último /tmp/iter269_*.json).
import glob
import json
import os
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
_f = sorted(glob.glob("/tmp/iter269_*.json"), key=os.path.getmtime)
if not _f:
    pytest.skip("rode ui_setup_iter269.py antes", allow_module_level=True)
ST = json.load(open(_f[-1]))
H = {"Authorization": f"Bearer {ST['tok']}"}


def _proc(min_atras):
    DB.revisoes_consumidor.update_one({"user_id": ST["uid"]}, {"$set": {"user_id": ST["uid"], "status": "processando", "erro": None,
                                                                      "inicio": datetime.now(timezone.utc) - timedelta(minutes=min_atras)}}, upsert=True)


class TestRevisaoStale:
    def test_10min_ainda_processando(self):
        _proc(10)
        r = requests.get(f"{BASE_URL}/api/revisao/consumidor/ultima", headers=H)
        assert r.status_code == 200
        assert r.json()["status"] == "processando"

    def test_13min_vira_erro(self):
        _proc(13)
        r = requests.get(f"{BASE_URL}/api/revisao/consumidor/ultima", headers=H)
        assert r.status_code == 200
        d = r.json()
        assert d["status"] == "erro" and "interrompida" in d["erro"]
        assert DB.revisoes_consumidor.find_one({"user_id": ST["uid"]})["status"] == "erro"


class TestSimulacaoUltima:
    def test_ultima_devolve_leitura_com_lido_em(self):
        import subprocess
        subprocess.run(["python3", "/app/backend/tests/ui_setup_iter269.py", "leitura", ST["uid"]], check=True, capture_output=True)
        r = requests.get(f"{BASE_URL}/api/simulacao/consumidor/ultima", headers=H)
        assert r.status_code == 200
        l = r.json().get("leitura") or {}
        assert l.get("tempo", {}).get("cnis", {}).get("tc") == 300
        assert datetime.fromisoformat(l["lido_em"]).tzinfo is not None
        assert "_id" not in r.json()
