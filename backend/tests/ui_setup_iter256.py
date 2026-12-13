# Iter 256 UI setup: 2 casos TEST_ com anexo só no caso A (tempo especial e motor) + consulta leitura-ppp plantada. "limpar" desfaz.
import io
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = Path("/tmp/ui256.json")
t = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30).json()
tok = t.get("session_token") or t.get("token")
h = {"Authorization": f"Bearer {tok}"}

if sys.argv[1:] == ["limpar"]:
    d = json.loads(F.read_text())
    for cid in d["consultas"]:
        print("conclui", cid, requests.post(f"{API}/office/consultas/{cid}/concluir", headers=h, timeout=30).status_code)
    for c in d["casos"]:
        print("caso", db.office_cases.delete_one({"case_id": c, "title": {"$regex": "^TEST_ UI256"}}).deleted_count)
    sys.exit(0)


def pdf():
    from reportlab.pdfgen import canvas
    b = io.BytesIO(); c = canvas.Canvas(b); c.drawString(72, 720, f"TEST_ {uuid.uuid4().hex}"); c.showPage(); c.save()
    return b.getvalue()


casos = [requests.post(f"{API}/office/cases", headers=h, json={"title": f"TEST_ UI256 caso {n}"}, timeout=30).json()["case_id"] for n in ("A", "B")]
cons = []
for slug in ("leitura-cnis-ppp", "planejamento-empresario"):
    r = requests.post(f"{API}/office/consultas/servico/{slug}/arquivos", headers=h, data={"case_id": casos[0], "kind": "cnis"},
                      files=[("file", ("TEST_cnis_caso_A.pdf", pdf(), "application/pdf"))], timeout=60)
    cons.append(r.json()["consulta_id"])
office_id = db.consultas.find_one({"consulta_id": cons[0]})["office_id"]
uid = db.consultas.find_one({"consulta_id": cons[0]})["user_id"]
now = datetime.now(timezone.utc)
ppp = f"cq_TEST{uuid.uuid4().hex[:8]}"
if not db.consultas.find_one({"office_id": office_id, "slug": "leitura-ppp", "case_id": None, "status": "em_andamento"}):
    db.consultas.insert_one({"consulta_id": ppp, "user_id": uid, "office_id": office_id, "slug": "leitura-ppp", "case_id": None, "status": "em_andamento",
                             "titulo": "Leitura do PPP", "arquivos": [], "criado_em": now, "atualizado_em": now})
    cons.append(ppp)
F.write_text(json.dumps({"token": tok, "casos": casos, "consultas": cons}))
print(json.dumps({"casos": casos, "consultas": cons}))
