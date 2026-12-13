# Iter 257 UI setup: casos TEST_ UI257 A/B; caso A com TE só CNIS (faltam 2) e leitura CNIS plantada; consulta plantada do cliente. "limpar" desfaz.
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
F = Path("/tmp/ui257.json")
t = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30).json()
h = {"Authorization": f"Bearer {t.get('session_token') or t.get('token')}"}

if sys.argv[1:] == ["limpar"]:
    d = json.loads(F.read_text())
    for cid in d["consultas"]:
        print("conclui", cid, requests.post(f"{API}/office/consultas/{cid}/concluir", headers=h, timeout=30).status_code)
    if d.get("cliente"):
        print("cliente", db.consultas.delete_one({"consulta_id": d["cliente"]}).deleted_count)
    for c in d["casos"]:
        print("caso", db.office_cases.delete_one({"case_id": c, "title": {"$regex": "^TEST_ UI257"}}).deleted_count)
    sys.exit(0)


def pdf():
    from reportlab.pdfgen import canvas
    b = io.BytesIO(); c = canvas.Canvas(b); c.drawString(72, 720, f"TEST_ {uuid.uuid4().hex}"); c.showPage(); c.save()
    return b.getvalue()


casos = [requests.post(f"{API}/office/cases", headers=h, json={"title": f"TEST_ UI257 caso {n}"}, timeout=30).json()["case_id"] for n in ("A", "B")]
cons = []
r = requests.post(f"{API}/office/consultas/servico/leitura-cnis-ppp/arquivos", headers=h, data={"case_id": casos[0], "kind": "cnis"},
                  files=[("file", ("TEST_doc_ui257.pdf", pdf(), "application/pdf"))], timeout=60).json()
cons.append(r["consulta_id"])
r = requests.post(f"{API}/office/consultas/servico/leitura-cnis/arquivos", headers=h, data={"case_id": casos[0], "kind": "CNIS"},
                  files=[("file", ("TEST_cnis_lido_ui257.pdf", pdf(), "application/pdf"))], timeout=60).json()
cons.append(r["consulta_id"])
db.consultas.update_one({"consulta_id": r["consulta_id"]}, {"$set": {"leitura": {"documento": "CNIS", "arq_id": r["arquivos"][0]["arq_id"], "nome": "TEST_cnis_lido_ui257.pdf",
                         "sugestoes": {"CNIS-01": {"estado": "conforme", "ancora": "TEST_ p1"}, "CNIS-02": {"estado": "conforme", "ancora": "TEST_ p1"}}}, "lido_em": datetime.now(timezone.utc)}})
tc = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30).json()
hc = {"Authorization": f"Bearer {tc.get('session_token') or tc.get('token')}"}
uid = requests.get(f"{API}/auth/me", headers=hc, timeout=30).json().get("user_id")
cli = f"cq_TEST{uuid.uuid4().hex[:8]}"
now = datetime.now(timezone.utc)
try:
    db.consultas.insert_one({"consulta_id": cli, "user_id": uid, "office_id": None, "slug": "relatorio-caso-especial", "case_id": None, "status": "em_andamento",
                             "titulo": "TEST_ Relatório de caso especial", "arquivos": [], "docs_meus": [], "criado_em": now, "atualizado_em": now})
except Exception as e:
    print("cliente plant falhou", e); cli = None
F.write_text(json.dumps({"casos": casos, "consultas": cons, "cliente": cli, "office_id": db.consultas.find_one({"consulta_id": cons[0]})["office_id"]}))
print(F.read_text())
print("cliente consultas:", [(i["consulta_id"], i.get("faltam")) for i in requests.get(f"{API}/consultas", headers=hc, timeout=30).json()])
print("office leitura-cnis A:", requests.get(f"{API}/office/consultas/servico/leitura-cnis", headers=h, params={"case_id": casos[0]}, timeout=30).json().get("faltam"))
