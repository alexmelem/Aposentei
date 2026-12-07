"""Iter172 UI: criar -> ESC (ilim_advogado, 24 de 30 usos no mês, custo de IA semeado) e imprime tokens; apagar <json>."""
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import iter169_seed as seed  # noqa: E402

API = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ["EXPO_BACKEND_URL"]).rstrip("/") + "/api"
N = datetime.now(timezone.utc)
if sys.argv[1] == "criar":
    uid, tok = seed.criar_usuario("TEST_ Iter172 UI ESC")
    oid = requests.post(f"{API}/offices", json={"name": "TEST_ Iter172 UI ESC", "kind": "escritorio"}, headers={"Authorization": f"Bearer {tok}"}, timeout=30).json()["office_id"]
    seed.db.users.update_one({"user_id": uid}, {"$set": {"perfil_inicial": "escritorio", "phone": "+5511999990174", "cpf": None}})
    seed.db.subscriptions.update_one({"office_id": oid}, {"$set": {"office_id": oid, "status": "ativa", "ilimitado": True, "plano": "ilim_advogado", "periodicidade": "mensal",
                                                                    "pago_ate": N + timedelta(days=15), "bloqueado": False}}, upsert=True)
    seed.db.consumos.insert_many([{"office_id": oid, "key": f"TEST_seed_{uuid.uuid4().hex}", "servico": "leitura-cnis", "creditos": 0,
                                   "status": "ilimitado", "at": N} for _ in range(24)])
    seed.db.ai_custos.insert_one({"at": N, "mes": (N - timedelta(hours=3)).strftime("%Y-%m"), "servico": "leitura-cnis", "rota": "/api/espaco/servico/leitura-cnis/usar",
                                  "office_id": oid, "user_id": uid, "provider": "anthropic", "model": "claude-test", "tok_in": 1000, "tok_out": 100, "custo_brl": 0.025})
    print(json.dumps({"ESC": {"uid": uid, "tok": tok, "oid": oid}}))
else:
    d = json.loads(sys.argv[2])
    for v in d.values():
        seed.db.ai_custos.delete_many({"office_id": v["oid"]})
        seed.apagar(v["uid"], [v["oid"]])
    print("apagado")
