# Iter 255 UI setup: tokens (dono do escritório e cliente) + consulta plantada do cliente. "limpar" conclui as consultas criadas.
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
F = Path("/tmp/ui255.json")


def tok_owner():
    t = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30).json()
    return t.get("session_token") or t.get("token")


def tok_cli():
    t = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30).json()
    return t.get("session_token") or t.get("token"), t["user"]["user_id"]


if sys.argv[1:] == ["limpar"]:
    d = json.loads(F.read_text())
    h = {"Authorization": f"Bearer {tok_owner()}"}
    for cid in json.loads(requests.get(f"{API}/office/consultas", headers=h, timeout=30).text):
        if cid["consulta_id"] in d.get("office", []) or cid["slug"] in ("leitura-cnis-ppp",) and cid["consulta_id"] not in d.get("pre", []):
            print("conclui", cid["consulta_id"], requests.post(f"{API}/office/consultas/{cid['consulta_id']}/concluir", headers=h, timeout=30).status_code)
    print("cli", db.consultas.update_one({"consulta_id": d["cli_cid"]}, {"$set": {"status": "concluida"}}).modified_count)
    sys.exit(0)

to = tok_owner()
tc, uid = tok_cli()
pre = [c["consulta_id"] for c in requests.get(f"{API}/office/consultas", headers={"Authorization": f"Bearer {to}"}, timeout=30).json()]
cid = f"cq_TEST{uuid.uuid4().hex[:8]}"
now = datetime.now(timezone.utc)
db.consultas.insert_one({"consulta_id": cid, "user_id": uid, "office_id": None, "slug": "simulacao-aposentadoria", "case_id": None, "status": "em_andamento",
                         "titulo": "TEST_ Simulação de aposentadoria", "arquivos": [], "lido_em": now, "criado_em": now, "atualizado_em": now})
from reportlab.pdfgen import canvas
buf = io.BytesIO(); c = canvas.Canvas(buf); c.drawString(72, 720, f"TEST_ CTPS {uuid.uuid4().hex}"); c.showPage(); c.save()
F.write_text(json.dumps({"owner": to, "cli": tc, "cli_cid": cid, "pre": pre, "pdf": "/tmp/test255_ctps.pdf"}))
Path("/tmp/test255_ctps.pdf").write_bytes(buf.getvalue())
print(json.dumps({"cli_cid": cid, "pre": pre}))
