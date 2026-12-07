"""Remove contas TEST_ Contador UI173 criadas nos últimos 15 minutos pela falha do setup (sem assinatura de folha)."""
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import iter169_seed as seed  # noqa: E402

lim = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=15)
for u in list(seed.db.users.find({"name": "TEST_ Contador UI173", "created_at": {"$gte": lim}}, {"user_id": 1})):
    oids = [o["office_id"] for o in seed.db.offices.find({"owner_user_id": u["user_id"]}, {"office_id": 1})]
    seed.apagar(u["user_id"], oids)
    print("apagado", u["user_id"], oids)
