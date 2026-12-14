# Iter272 UI setup/cleanup: usuário TEST_ com simulacao-beneficio pago + CNIS real (/tmp/cnis.pdf) já lido. Uso: python ui_setup_iter272.py setup|cleanup
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import jwt
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
F = "/tmp/ui272.json"
now = lambda: datetime.now(timezone.utc)  # noqa: E731

if sys.argv[1] == "setup":
    uid = "TEST_u272ui_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_ It272 UI", "role": "user", "perfil_inicial": "anterior", "sexo": "M",
                         "phone": "11999998888", "terms_accepted_at": now(), "ia_consent_at": now(), "created_at": now(), "onboarding_done": True})
    pid = "TEST_ped272ui_" + uuid.uuid4().hex[:8]
    db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "simulacao-beneficio", "status": "pago", "paid_at": now(), "created_at": now()})
    t = int(now().timestamp()) - 5
    tok = jwt.encode({"sub": uid, "iat": t, "exp": t + 7200}, os.environ["JWT_SECRET"], algorithm="HS256")
    h = {"Authorization": f"Bearer {tok}"}
    with open("/tmp/cnis.pdf", "rb") as f:
        did = requests.post(f"{API}/upload", headers=h, files={"file": ("TEST_cnis.pdf", f, "application/pdf")}, data={"kind": "cnis"}, timeout=90).json()["doc_id"]
    r = requests.post(f"{API}/simulacao/consumidor/documentos", headers=h, timeout=240)
    print("documentos", r.status_code)
    json.dump({"uid": uid, "pid": pid, "tok": tok, "docs": [did]}, open(F, "w"))
    open("/tmp/tok272", "w").write(tok)
else:
    d = json.load(open(F))
    h = {"Authorization": f"Bearer {d['tok']}"}
    for x in d["docs"]:
        requests.delete(f"{API}/documents/{x}", headers=h, timeout=30)
    db.documents.delete_many({"doc_id": {"$in": d["docs"]}, "user_id": d["uid"]})
    db.users.delete_one({"user_id": d["uid"]})
    db.servico_pedidos.delete_one({"pedido_id": d["pid"]})
    db.simulacoes.delete_one({"user_id": d["uid"]})
    db.ilim_pf_usos.delete_many({"user_id": d["uid"]})
    print("cleaned", d["uid"])
