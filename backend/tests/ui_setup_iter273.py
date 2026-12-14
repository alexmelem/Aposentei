# Iter273 UI setup/cleanup: usuário TEST_ SEM sexo/deficiência, simulacao-beneficio pago, CNIS real (/tmp/cnis.pdf) e uma conferência pronta. Uso: python ui_setup_iter273.py setup|cleanup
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
F = "/tmp/ui273.json"
now = lambda: datetime.now(timezone.utc)  # noqa: E731

if sys.argv[1] == "setup":
    uid = "TEST_u273ui_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_ It273 UI", "role": "user", "perfil_inicial": "anterior",
                         "phone": "11999998888", "terms_accepted_at": now(), "ia_consent_at": now(), "created_at": now(), "onboarding_done": True})
    pid = "TEST_ped273ui_" + uuid.uuid4().hex[:8]
    db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "simulacao-beneficio", "status": "pago", "paid_at": now(), "created_at": now()})
    cid = "TEST_cf273ui_" + uuid.uuid4().hex[:8]
    db.conferences.insert_one({"conf_id": cid, "user_id": uid, "docs": [], "created_at": now(), "status": "pronto",
                               "result": {"beneficio": "Aposentadoria", "itens": [{"requisito": "Tempo", "situacao": "Cumprido", "detalhe": "TEST_"}], "sintese": [], "conclusao": "TEST_"}})
    t = int(now().timestamp()) - 5
    tok = jwt.encode({"sub": uid, "iat": t, "exp": t + 7200}, os.environ["JWT_SECRET"], algorithm="HS256")
    h = {"Authorization": f"Bearer {tok}"}
    with open("/tmp/cnis.pdf", "rb") as f:
        did = requests.post(f"{API}/upload", headers=h, files={"file": ("TEST_cnis.pdf", f, "application/pdf")}, data={"kind": "cnis"}, timeout=90).json()["doc_id"]
    print("private-ack", requests.post(f"{API}/me/private-ack", headers=h, timeout=30).status_code)
    json.dump({"uid": uid, "pid": pid, "cid": cid, "tok": tok, "docs": [did]}, open(F, "w"))
    open("/tmp/tok273", "w").write(tok)
    print(uid, cid)
else:
    d = json.load(open(F))
    h = {"Authorization": f"Bearer {d['tok']}"}
    for x in d["docs"]:
        requests.delete(f"{API}/documents/{x}", headers=h, timeout=30)
    db.documents.delete_many({"doc_id": {"$in": d["docs"]}, "user_id": d["uid"]})
    db.users.delete_one({"user_id": d["uid"]})
    db.servico_pedidos.delete_one({"pedido_id": d["pid"]})
    db.conferences.delete_one({"conf_id": d["cid"]})
    db.simulacoes.delete_one({"user_id": d["uid"]})
    db.relatorios.delete_many({"user_id": d["uid"]})
    db.ilim_pf_usos.delete_many({"user_id": d["uid"]})
    print("cleaned", d["uid"])
