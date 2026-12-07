"""Iter181 repro: cliente em teste de 24 h compra o Recorrente durante o teste (conta 'a' de /tmp/ui181.json)."""
import asyncio
import json
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")
import cobranca as _cob  # noqa: E402
from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402

BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
d = json.load(open("/tmp/ui181.json"))
a = d["a"]
h = {**a["h"], "X-Office-Id": a["oid"]}
print("pedido peca durante teste:", requests.post(f"{BASE}/office/billing/orders", json={"peca": True}, headers=h, timeout=30).json().get("detail"))
r = requests.post(f"{BASE}/office/billing/orders", json={"plano": "ilim_escritorio", "periodicidade": "mensal"}, headers=h, timeout=60)
print("pedido plano:", r.status_code, [i["codigo"] for i in r.json().get("itens", [])], r.json().get("total"))


async def go():
    cli = AsyncIOMotorClient(os.environ["MONGO_URL"])
    db = cli[os.environ["DB_NAME"]]
    await _cob.pagar_pedido(db, r.json()["order_id"])
    s = await db.subscriptions.find_one({"office_id": a["oid"]}, {"_id": 0})
    print("sub apos pagar:", {k: s.get(k) for k in ("status", "ilimitado", "teste_24h", "peca", "folha", "pago_ate", "adicionais_pago_ate")})
    print("itens da proxima renovacao:", [i["codigo"] for i in _cob.montar_itens(s["plano"], "mensal", False, False, 0, 0, bool((s.get("folha") or {}).get("ativa")), bool((s.get("peca") or {}).get("ativa")))])
    cli.close()

asyncio.run(go())
