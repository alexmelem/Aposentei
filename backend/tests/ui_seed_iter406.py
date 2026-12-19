"""Iter406 UI: semeia/limpa lançamentos TEST no escritório de /tmp/iter336.json. Uso: seed | clean"""
import json, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
OID = json.load(open("/tmp/iter336.json"))["owner"]["office_id"]
h = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
ant = f"{h.year}-{h.month - 1:02d}-10" if h.month > 1 else f"{h.year}-01-02"
L = lambda i, t, d, v, c, p: {"office_id": OID, "lanc_id": f"lc_TEST406ui{i}", "tipo": t, "descricao": d, "valor": v, "categoria": c, "pago_em": p, "removido_em": None, "vencimento": p}  # noqa: E731
if sys.argv[1] == "seed":
    db.gestao_lanc.insert_many([L(1, "receber", "Honorários", 5000.0, "honorarios", h.isoformat()), L(2, "pagar", "Aluguel", 1200.0, "aluguel", h.isoformat()),
                                L(3, "pagar", "DAS do Simples", 300.0, "impostos", h.isoformat()), L(4, "receber", "Honorários", 2000.0, "honorarios", ant),
                                L(5, "pagar", "Aluguel", 3000.0, "aluguel", ant)])
    print("seeded", OID)
else:
    db.gestao_lanc.delete_many({"office_id": OID, "lanc_id": {"$regex": "^lc_TEST406ui"}})
    db.gasto_metas.delete_many({"office_id": OID})
    db.cobranca_avisos.delete_many({"office_id": OID, "etapa": "meta_gasto"})
    print("cleaned")
