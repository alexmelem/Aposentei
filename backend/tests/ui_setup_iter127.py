"""UI setup iter127: consumidor TEST_ com pedido pago de recurso-negativa (sem documentos) e convidado novo com convite pendente.
`docs` planta CNIS e Carta do INSS; `cleanup` apaga só pelos ids gravados em /tmp/it127_setup.json."""
import json, os, sys, uuid
from datetime import datetime, timezone
import requests
sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB
ARQ = "/tmp/it127_setup.json"


def signup(tag, email=None):
    email = email or f"test_it127ui_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": f"TEST_ {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    r.raise_for_status()
    return email, r.json()["user"]["user_id"], {"Authorization": f"Bearer {r.json()['session_token']}"}


cmd = sys.argv[1] if len(sys.argv) > 1 else "setup"
if cmd == "cleanup":
    d = json.load(open(ARQ))
    for oid in d["offices"]:
        for c in ("office_clients", "office_members", "office_cases"):
            DB[c].delete_many({"office_id": oid})
        DB.offices.delete_one({"office_id": oid})
    for x in d["docs"]:
        DB.documents.delete_one({"doc_id": x})
    for x in d["pedidos"]:
        DB.servico_pedidos.delete_one({"pedido_id": x})
    for uid in d["users"]:
        for c in ("pecas", "lacunas_curadoria", "conferencias_motor", "peca_sugestoes", "registros_declarados", "user_sessions", "acesso_sessoes"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    print("cleanup ok")
elif cmd == "docs":
    d = json.load(open(ARQ))
    for kind in ("cnis", "carta_inss"):
        did = f"TEST_doc_{uuid.uuid4().hex[:8]}"
        DB.documents.insert_one({"doc_id": did, "user_id": d["consu_uid"], "kind": kind, "filename": f"TEST_{kind}.pdf", "deleted_at": None, "created_at": datetime.now(timezone.utc)})
        d["docs"].append(did)
    json.dump(d, open(ARQ, "w"), indent=1)
    print("docs ok")
else:
    out = {"users": [], "offices": [], "docs": [], "pedidos": []}
    email, uid, h = signup("consu")
    out["users"].append(uid)
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=h, timeout=30)
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    pid = f"TEST_pd_{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "recurso-negativa", "status": "pago", "created_at": datetime.now(timezone.utc)})
    out["pedidos"].append(pid)
    out["consu"], out["consu_uid"] = email, uid
    em, uidd, hd = signup("dono")
    out["users"].append(uidd)
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "escritorio"}, headers=hd, timeout=30)
    r = requests.post(f"{BASE}/espacos", json={"catalogo": "escritorio", "nome": "TEST_ Escritorio 127 UI"}, headers=hd, timeout=30)
    r.raise_for_status(); out["offices"].append(r.json()["office_id"])
    requests.post(f"{BASE}/me/private-ack", headers=hd, timeout=30)
    ce = f"test_it127ui_conv_{uuid.uuid4().hex[:6]}@example.com"
    out["token"] = requests.post(f"{BASE}/office/invites", json={"email": ce, "role": "apoio"}, headers=hd, timeout=30).json()["invite_token"]
    _, uidc, hc = signup("conv", ce)
    out["users"].append(uidc)
    requests.post(f"{BASE}/me/private-ack", headers=hc, timeout=30)
    out["conv"] = ce
    json.dump(out, open(ARQ, "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("consu", "conv", "token")}))
