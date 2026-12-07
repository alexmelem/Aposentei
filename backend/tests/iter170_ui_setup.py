"""Iter170 UI: criar -> 1 consumidor TEST_ (perfil consumidor) e 1 dono TEST_ de escritório com Ilimitado Advogado mensal (15 dias); apagar <json>."""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import iter169_seed as seed  # noqa: E402

API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
if sys.argv[1] == "criar":
    out = {}
    uid, tok = seed.criar_usuario("TEST_ Iter170 UI PF")
    seed.db.users.update_one({"user_id": uid}, {"$set": {"perfil_inicial": "consumidor", "phone": "+5511999990170", "cpf": None}})
    out["PF"] = {"uid": uid, "tok": tok, "oid": None}
    uid, tok = seed.criar_usuario("TEST_ Iter170 UI Esc")
    oid = requests.post(f"{API}/offices", json={"name": "TEST_ Iter170 UI Esc", "kind": "escritorio"}, headers={"Authorization": f"Bearer {tok}"}, timeout=30).json()["office_id"]
    seed.db.users.update_one({"user_id": uid}, {"$set": {"perfil_inicial": "escritorio", "phone": "+5511999990171", "cpf": None}})
    seed.db.subscriptions.update_one({"office_id": oid}, {"$set": {"office_id": oid, "status": "ativa", "ilimitado": True, "plano": "ilim_advogado", "periodicidade": "mensal",
                                                                    "pago_ate": datetime.now(timezone.utc) + timedelta(days=15), "bloqueado": False}}, upsert=True)
    out["ESC"] = {"uid": uid, "tok": tok, "oid": oid}
    print(json.dumps(out))
else:
    d = json.loads(sys.argv[2])
    for v in d.values():
        seed.db.servico_pedidos.delete_many({"user_id": v["uid"]})
        seed.apagar(v["uid"], [v["oid"]] if v["oid"] else [])
    print("apagado")
