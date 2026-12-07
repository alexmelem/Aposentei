"""Iter171 UI: criar -> PF (Ilimitado consumidor ativo), PF5 (já usou 5 no mês), ESCA (ilim_advogado sem IA), ESCB (ilim_advogado, IA ativa, 30 usos = limite); apagar <json>."""
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import iter169_seed as seed  # noqa: E402
import cobranca as cob  # noqa: E402

API = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ["EXPO_BACKEND_URL"]).rstrip("/") + "/api"
N = datetime.now(timezone.utc)
if sys.argv[1] == "criar":
    out = {}
    for k in ("PF", "PF5"):
        uid, tok = seed.criar_usuario(f"TEST_ Iter171 UI {k}")
        seed.db.users.update_one({"user_id": uid}, {"$set": {"perfil_inicial": "consumidor", "phone": "+5511999990172", "cpf": None}})
        seed.db.servico_pedidos.insert_one({"pedido_id": f"sp_test_{uuid.uuid4().hex[:8]}", "user_id": uid, "slug": "ilimitado-consumidor", "status": "pago",
                                            "centavos": 9990, "created_at": N, "paid_at": N, "pago_ate": N + timedelta(days=20)})
        out[k] = {"uid": uid, "tok": tok, "oid": None}
    for sl in ("relatorio-caso", "relatorio-caso-especial", "revisao-beneficio", "pagamento-nao-recebido", "preparacao-pericia"):
        seed.db.ilim_pf_usos.insert_one({"user_id": out["PF5"]["uid"], "slug": sl, "mes": cob.inicio_mes(), "at": N})
    for k in ("ESCA", "ESCB"):
        uid, tok = seed.criar_usuario(f"TEST_ Iter171 UI {k}")
        oid = requests.post(f"{API}/offices", json={"name": f"TEST_ Iter171 UI {k}", "kind": "escritorio"}, headers={"Authorization": f"Bearer {tok}"}, timeout=30).json()["office_id"]
        seed.db.users.update_one({"user_id": uid}, {"$set": {"perfil_inicial": "escritorio", "phone": "+5511999990173", "cpf": None}})
        extra = {"ia": {"ativa": True, "franquia": 150, "restante": 150, "ciclo": "x"}} if k == "ESCB" else {}
        seed.db.subscriptions.update_one({"office_id": oid}, {"$set": {"office_id": oid, "status": "ativa", "ilimitado": True, "plano": "ilim_advogado", "periodicidade": "mensal",
                                                                        "pago_ate": N + timedelta(days=15), "bloqueado": False, **extra}}, upsert=True)
        out[k] = {"uid": uid, "tok": tok, "oid": oid}
    seed.db.consumos.insert_many([{"office_id": out["ESCB"]["oid"], "key": f"TEST_seed_{uuid.uuid4().hex}", "servico": "leitura-cnis", "creditos": 0,
                                   "status": "ilimitado", "at": N} for _ in range(30)])
    print(json.dumps(out))
else:
    d = json.loads(sys.argv[2])
    for v in d.values():
        seed.db.servico_pedidos.delete_many({"user_id": v["uid"]})
        seed.db.ilim_pf_usos.delete_many({"user_id": v["uid"]})
        if v["oid"]:
            seed.db.office_ai_history.delete_many({"office_id": v["oid"]})
        seed.apagar(v["uid"], [v["oid"]] if v["oid"] else [])
    print("apagado")
