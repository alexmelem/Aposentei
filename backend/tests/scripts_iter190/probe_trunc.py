import sys; sys.path.insert(0, "/app/backend"); sys.path.insert(0, "/app/backend/tests")
import os, io
from dotenv import load_dotenv; load_dotenv("/app/backend/.env")
from datetime import datetime, timezone
from pymongo import MongoClient
from pypdf import PdfReader
import server as S
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
m = DB.conferencias_motor.find_one({"saida.resultados.0": {"$exists": True}}, {"_id": 0, "saida": 1, "docs": 1})
t = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(S._motor_pdf({"name": "T"}, {**m, "created_at": datetime.now(timezone.utc)}))).pages)
print("header:", "Passo a passo de aplicação" in t, "| 30 dias:", "30 dias" in t, "| Meu INSS:", "Meu INSS" in t)
p = S._plano_conf({"itens": [{"requisito": f"r{i}", "situacao": "Não cumprido"} for i in range(7)]})
print("plano 7 pendentes ->", len(p), "last:", p[-1]["passo"])
