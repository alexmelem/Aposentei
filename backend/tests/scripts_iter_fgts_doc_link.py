# Planta 1 consulta FGTS TEST_ (resultado + PDF) no espaço da UI e testa o link de documento (5 min) pelas URLs públicas
import json, os, sys
from datetime import datetime, timezone
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
s = json.load(open("/tmp/ui_fgts_iter.json"))
H = {"Authorization": f"Bearer {s['tok']}"}
cid = "fg_TESTiterui01"
DB.fgts_consultas.delete_many({"office_id": s["oid"], "cid": cid})
DB.fgts_docs.delete_many({"office_id": s["oid"], "cid": cid})
pdf = open("/tmp/ld.pdf", "rb").read()
DB.fgts_consultas.insert_one({"office_id": s["oid"], "cid": cid, "tipo": "crf", "alvo": "12345678000190", "periodo": "", "n_docs": 1, "por": s["uid"], "created_at": datetime.now(timezone.utc),
                              "resultado": {"situacao": "REGULAR", "razao_social": "TEST_ EMPRESA LTDA", "validade_fim_data": "31/12/2026", "crf": "2026TEST", "parcial": False}})
DB.fgts_docs.insert_one({"office_id": s["oid"], "cid": cid, "i": 0, "tipo": "pdf", "dados": pdf, "created_at": datetime.now(timezone.utc)})
l = requests.get(f"{BASE}/api/office/fgts/consultas", headers=H).json()
print("lista:", [(c["cid"], c["resultado"]["situacao"], c["created_at"]) for c in l["consultas"]], "configurado:", l["configurado"])
r = requests.get(f"{BASE}/api/office/fgts/consultas/{cid}/doc/0", headers=H)
print("link:", r.status_code, r.json().get("url", "")[:20])
d = requests.get(BASE + r.json()["url"])
print("doc:", d.status_code, d.headers.get("content-type"), d.headers.get("content-security-policy"), d.content[:4])
print("doc 404 idx:", requests.get(f"{BASE}/api/office/fgts/consultas/{cid}/doc/5", headers=H).status_code)
print("ticket inválido:", requests.get(f"{BASE}/api/fgts/doc/xxx").status_code)
if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    DB.fgts_consultas.delete_many({"office_id": s["oid"], "cid": cid}); DB.fgts_docs.delete_many({"office_id": s["oid"], "cid": cid}); print("limpo")
