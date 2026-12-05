"""UI setup iter132: dono de escritório TEST_ com 1 caso e consumo recente de recurso-indeferimento (questionário no escritório).
`cleanup` apaga só o que foi criado (ids em /tmp/it132_office_ui.json)."""
import json, os, sys, uuid
from datetime import datetime, timezone
import requests
sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB
ARQ = "/tmp/it132_office_ui.json"
cmd = (sys.argv[1:] or ["setup"])[0]

if cmd == "setup":
    email = f"test_it132of_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": "TEST_ It132 Office", "phone": "11987654321", "accept_terms": True}, timeout=30)
    r.raise_for_status()
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    uid = r.json()["user"]["user_id"]
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "escritorio"}, headers=h, timeout=30)
    o = requests.post(f"{BASE}/espacos", json={"catalogo": "escritorio", "nome": "TEST_ Escritorio UI 132"}, headers=h, timeout=30)
    o.raise_for_status()
    oid = o.json()["office_id"]
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    c = requests.post(f"{BASE}/office/cases", json={"title": "TEST_ caso UI 132"}, headers=h, timeout=30)
    c.raise_for_status()
    cid = f"TEST_cs_{uuid.uuid4().hex[:8]}"
    DB.consumos.insert_one({"consumo_id": cid, "office_id": oid, "user_id": uid, "servico": "recurso-indeferimento", "status": "debitado", "creditos": 0, "at": datetime.now(timezone.utc)})
    json.dump({"email": email, "uid": uid, "office_id": oid, "case_id": c.json()["case_id"]}, open(ARQ, "w"), indent=1)
    print(email, oid, c.json()["case_id"])
else:
    out = json.load(open(ARQ))
    oid, uid = out["office_id"], out["uid"]
    for col in ("office_clients", "office_members", "office_cases", "case_events", "peca_questionarios", "consumos"):
        DB[col].delete_many({"office_id": oid})
    for pid in DB.pecas.distinct("peca_id", {"office_id": oid}):
        DB.peca_downloads.delete_many({"peca_id": pid})
    DB.pecas.delete_many({"office_id": oid})
    DB.offices.delete_one({"office_id": oid})
    for col in ("notifications", "user_sessions", "acesso_sessoes"):
        DB[col].delete_many({"user_id": uid})
    DB.users.delete_one({"user_id": uid})
    print("cleanup ok")
