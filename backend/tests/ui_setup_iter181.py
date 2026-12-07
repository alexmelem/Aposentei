"""Iter181 UI setup/cleanup: contas TEST_ de escritório para o link de teste e o adicional de peça. Uso: python ui_setup_iter181.py [setup|cleanup]"""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv  # noqa: E402
load_dotenv("/app/backend/.env")
from test_iter173_folha import _office, seed  # noqa: E402

F = Path("/tmp/ui181.json")

if sys.argv[1] == "setup":
    from server import make_jwt
    a, b = _office("escritorio"), _office("escritorio")
    seed.db.subscriptions.delete_many({"office_id": a["oid"]})
    seed.db.subscriptions.update_one({"office_id": b["oid"]}, {"$set": {"plano": "ilim_escritorio", "folha": {"ativa": False}, "pago_ate": datetime.now(timezone.utc) + timedelta(days=20)}})
    for o in (a, b):
        seed.db.users.update_one({"user_id": o["uid"]}, {"$set": {"perfil": "escritorio"}})
    adm = seed.db.users.find_one({"email": "equipe@inssfacil.com"}, {"_id": 0, "user_id": 1})
    F.write_text(json.dumps({"a": a, "b": b, "adm": make_jwt(adm["user_id"])}))
    print(F.read_text())
else:
    d = json.loads(F.read_text())
    for k in ("a", "b"):
        o = d[k]
        seed.db.billing_orders.delete_many({"office_id": o["oid"]})
        seed.apagar(o["uid"], [o["oid"]])
    for t in d.get("tokens", []):
        seed.db.teste_links.delete_one({"token": t})
    n = seed.db.teste_links.delete_many({"nome": "TEST_ UI181"}).deleted_count
    print("cleanup ok", n)
