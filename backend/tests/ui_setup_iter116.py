"""UI setup iter116: usuário TEST com pedido pago (≤7 dias e assinatura >7 dias), conferência pronta e motor (tempo conferido), transferência ativa."""
import os
import sys
import json
import uuid
from datetime import datetime, timezone, timedelta

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", ".env"))
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
RUN = uuid.uuid4().hex[:6]
NOW = datetime.now(timezone.utc)

import conferencia
from test_motor_estorno_puro import entrada

email = f"test_it116_ui_{RUN}@example.com"
r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "Teste123!", "name": "TEST It116 UI", "phone": "11987654321", "accept_terms": True}, timeout=30)
r.raise_for_status()
uid = r.json()["user"]["user_id"]
h = {"Authorization": f"Bearer {r.json()['session_token']}"}
peds = []
for dias, per, nome in ((2, None, "TEST Relatório 2d"), (10, "mensal", "TEST Assinatura 10d")):
    pid = f"TEST_ped_{uuid.uuid4().hex[:8]}"
    t = NOW - timedelta(days=dias)
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "relatorio-caso", "nome": nome, "centavos": 9700 if not per else 64900, "status": "pago",
                                   "forma": "PIX", "periodicidade": per, "modelo": "assinatura" if per else "avulso", "paid_at": t, "created_at": t, "isento": False})
    peds.append(pid)
DB.conferencias_motor.insert_one({"motor_id": f"TEST_m_{RUN}", "user_id": uid, "saida": conferencia.executar(entrada(), "base-teste-1"), "created_at": NOW})
DB.conferences.insert_one({"conference_id": f"TEST_cf_{RUN}", "user_id": uid, "status": "pronto", "created_at": NOW,
                           "conf_id": f"TEST_cf_{RUN}", "result": {"itens": [], "beneficio": "Aposentadoria por idade", "conclusao": "TEST conclusão da conferência.", "normas": ["IN 128"]}})
tr = requests.post(f"{BASE}/app/casos/meu/transferencia", json={"itens": ["documentos"], "consentimento": True}, headers=h, timeout=30)
print(json.dumps({"email": email, "user_id": uid, "pedidos": peds, "transf": tr.status_code, "transf_body": tr.text[:200]}))
