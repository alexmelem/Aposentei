"""UI setup iter128: consumidor TEST_ pago (recurso-negativa) com CNIS e Carta do INSS, e consumidor TEST_ sem pagamento.
`cleanup` apaga só pelos ids gravados em /tmp/it128_setup.json."""
import json, os, sys, uuid
from datetime import datetime, timezone
import requests
sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB
ARQ = "/tmp/it128_setup.json"


def signup(tag):
    email = f"test_it128ui_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": f"TEST_ {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    r.raise_for_status()
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=h, timeout=30)
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    return email, r.json()["user"]["user_id"]


if (sys.argv[1:] or ["setup"])[0] == "cleanup":
    d = json.load(open(ARQ))
    for x in d["docs"]:
        DB.documents.delete_one({"doc_id": x})
    for x in d["pedidos"]:
        DB.servico_pedidos.delete_one({"pedido_id": x})
    for uid in d["users"]:
        for pid in DB.pecas.distinct("peca_id", {"user_id": uid}):
            DB.peca_downloads.delete_many({"peca_id": pid})
        for c in ("pecas", "lacunas_curadoria", "conferencias_motor", "peca_sugestoes", "user_sessions", "acesso_sessoes", "quizzes"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    print("cleanup ok")
else:
    out = {"users": [], "docs": [], "pedidos": []}
    out["pago"], uid = signup("pago")
    out["users"].append(uid)
    pid = f"TEST_pd_{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "recurso-negativa", "status": "pago", "created_at": datetime.now(timezone.utc)})
    out["pedidos"].append(pid)
    for kind in ("cnis", "carta_inss"):
        did = f"TEST_doc_{uuid.uuid4().hex[:8]}"
        DB.documents.insert_one({"doc_id": did, "user_id": uid, "kind": kind, "filename": f"TEST_{kind}.pdf", "deleted_at": None, "created_at": datetime.now(timezone.utc)})
        out["docs"].append(did)
    out["livre"], uid2 = signup("livre")
    out["users"].append(uid2)
    json.dump(out, open(ARQ, "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("pago", "livre")}))
