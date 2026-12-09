"""Iter204 UI: confere o PDF do resultado gerado pela tela (cliente, emissão, selo) e, com 'limpar', apaga o resultado TEST_ da UI."""
import os, sys
from io import BytesIO
import requests
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/backend/.env"); load_dotenv("/app/frontend/.env")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
uid = DB.users.find_one({"email": "teste@inssfacil.com"})["user_id"]
docs = list(DB.motor_resultados.find({"user_id": uid, "dados.cliente": {"$regex": "^TEST_ UI"}}, {"_id": 0, "rid": 1, "resultado.cliente": 1, "resultado.em": 1}))
if sys.argv[1:] == ["limpar"]:
    rids = [d["rid"] for d in docs]
    print("motor", DB.motor_resultados.delete_many({"rid": {"$in": rids}}).deleted_count,
          "lembretes", DB.lembretes_planejamento.delete_many({"rid": {"$in": rids}}).deleted_count,
          "passos", DB.passos_feitos.delete_many({"ref": {"$in": [f"motor:{r}" for r in rids]}}).deleted_count)
    sys.exit()
tok = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=60).json()["session_token"]
from pypdf import PdfReader
for d in docs:
    p = requests.get(f"{API}/motores/resultado/{d['rid']}/pdf", headers={"Authorization": f"Bearer {tok}"}, timeout=60)
    pages = [x.extract_text() or "" for x in PdfReader(BytesIO(p.content)).pages]
    t = "\n".join(pages)
    print(d["rid"], d["resultado"], p.status_code, "pages", len(pages))
    for s in ("TEST_ UI Cliente 204", "08/12/2026", "2 PONTOS DE ATENÇÃO", "2 pontos pedem atenção", "(s)", d["rid"][-8:].upper()):
        print(f"  {s!r}: {s in t}")
