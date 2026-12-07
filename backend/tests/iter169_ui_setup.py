"""Iter169 UI: cria (criar) ou apaga (apagar <json>) 2 donos TEST_: A=escritório novo (teste grátis livre), B=contábil bloqueado com aviso."""
import json
import os
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import iter169_seed as seed  # noqa: E402

API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
if sys.argv[1] == "criar":
    out = {}
    for k, kind in (("A", "escritorio"), ("B", "contabil")):
        uid, tok = seed.criar_usuario(f"TEST_ Iter169 UI {kind}")
        oid = requests.post(f"{API}/offices", json={"name": f"TEST_ Iter169 UI {kind}", "kind": kind}, headers={"Authorization": f"Bearer {tok}"}, timeout=30).json()["office_id"]
        out[k] = {"uid": uid, "tok": tok, "oid": oid}
    seed.db.subscriptions.update_one({"office_id": out["B"]["oid"]}, {"$set": {"office_id": out["B"]["oid"], "status": "ativa", "ilimitado": True, "plano": "ilim_contador",
                                     "periodicidade": "mensal", "bloqueado": True, "aviso_cobranca": {"etapa": "bloqueio", "titulo": "Uso dos serviços bloqueado por atraso",
                                     "texto": "TEST_ aviso de bloqueio", "invoice_url": None, "vencimento": "2026-12-01"}}}, upsert=True)
    print(json.dumps(out))
else:
    d = json.loads(sys.argv[2])
    for v in d.values():
        seed.apagar(v["uid"], [v["oid"]])
    print("apagado")
