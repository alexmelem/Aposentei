"""UI setup iter130: consumidor TEST_ pago (recurso-negativa 1º grau) com peça de 1º grau gerada (IA real).
`decisao` planta o documento decisao_junta; `pago2` planta pedido de 2º grau pago; `cleanup` apaga só os ids de /tmp/it130_ui.json."""
import json, os, sys, uuid
from datetime import datetime, timezone
import requests
sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB
ARQ = "/tmp/it130_ui.json"
cmd = (sys.argv[1:] or ["setup"])[0]


def doc(uid, kind, out):
    did = f"TEST_doc_{uuid.uuid4().hex[:8]}"
    DB.documents.insert_one({"doc_id": did, "user_id": uid, "kind": kind, "filename": f"TEST_{kind}.pdf", "deleted_at": None, "created_at": datetime.now(timezone.utc)})
    out["docs"].append(did)


if cmd == "setup":
    email = f"test_it130ui_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": "TEST_ It130 UI", "phone": "11987654321", "accept_terms": True}, timeout=30)
    r.raise_for_status()
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    uid = r.json()["user"]["user_id"]
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=h, timeout=30)
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    out = {"email": email, "uid": uid, "docs": [], "pedidos": []}
    pid = f"TEST_pd_{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "recurso-negativa", "status": "pago", "created_at": datetime.now(timezone.utc)})
    out["pedidos"].append(pid)
    for k in ("cnis", "carta_inss"):
        doc(uid, k, out)
    json.dump(out, open(ARQ, "w"), indent=1)
    r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "relato": "TEST_ Recebi a carta de indeferimento em 10/11/2026. Trabalhei na roça de 1990 a 2000 com meu pai."}, headers=h, timeout=300)
    out["peca_status"] = r.status_code
    json.dump(out, open(ARQ, "w"), indent=1)
    print(email, r.status_code)
else:
    out = json.load(open(ARQ))
    if cmd == "decisao":
        doc(out["uid"], "decisao_junta", out)
    elif cmd == "pago2":
        pid = f"TEST_pd_{uuid.uuid4().hex[:8]}"
        DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": out["uid"], "slug": "recurso-negativa", "status": "pago", "grau": "segundo_grau",
                                       "nome": "TEST_ (segundo grau)", "centavos": 1, "created_at": datetime.now(timezone.utc)})
        out["pedidos"].append(pid)
    elif cmd == "cleanup":
        uid = out["uid"]
        for d in out["docs"]:
            DB.documents.delete_one({"doc_id": d})
        for p in out["pedidos"]:
            DB.servico_pedidos.delete_one({"pedido_id": p})
        DB.servico_pedidos.delete_many({"user_id": uid})
        for pid in DB.pecas.distinct("peca_id", {"user_id": uid}):
            DB.peca_downloads.delete_many({"peca_id": pid})
        for c in ("pecas", "lacunas_curadoria", "conferencias_motor", "notifications", "user_sessions", "documents", "peca_sugestoes"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
        print("cleanup ok")
    json.dump(out, open(ARQ, "w"), indent=1)
    print(cmd, "ok")
