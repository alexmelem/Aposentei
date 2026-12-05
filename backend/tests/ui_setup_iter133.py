"""UI setup iter133: consumidor TEST_ com recurso-negativa, analise-revisao e leitura-cnis pagos (cnis+carta_inss) e espaço escritório TEST_ com caso.
`cleanup` apaga só o que foi criado (ids em /tmp/it133_ui.json)."""
import json, os, sys, uuid
from datetime import datetime, timezone
import requests
sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB
ARQ = "/tmp/it133_ui.json"
cmd = (sys.argv[1:] or ["setup"])[0]


def novo(tag, perfil):
    email = f"test_it133ui{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": f"TEST_ It133 UI {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    r.raise_for_status()
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": perfil}, headers=h, timeout=30)
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    return email, r.json()["user"]["user_id"], h


if cmd == "setup":
    email, uid, h = novo("c", "consumidor")
    out = {"email": email, "uid": uid, "docs": []}
    for slug in ("recurso-negativa", "analise-revisao", "leitura-cnis"):
        DB.servico_pedidos.insert_one({"pedido_id": f"TEST_pd_{uuid.uuid4().hex[:8]}", "user_id": uid, "slug": slug, "status": "pago", "created_at": datetime.now(timezone.utc)})
    for k in ("cnis", "carta_inss"):
        did = f"TEST_doc_{uuid.uuid4().hex[:8]}"
        DB.documents.insert_one({"doc_id": did, "user_id": uid, "kind": k, "filename": f"TEST_{k}.pdf", "deleted_at": None, "created_at": datetime.now(timezone.utc)})
        out["docs"].append(did)
    oe, ouid, oh = novo("o", "escritorio")
    r = requests.post(f"{BASE}/espacos", json={"catalogo": "escritorio", "nome": "TEST_ Escritorio 133 UI"}, headers=oh, timeout=30)
    r.raise_for_status()
    out.update({"o_email": oe, "o_uid": ouid, "office_id": r.json()["office_id"]})
    c = requests.post(f"{BASE}/office/cases", json={"title": "TEST_ caso 133 UI"}, headers=oh, timeout=30)
    c.raise_for_status()
    out["case_id"] = c.json()["case_id"]
    json.dump(out, open(ARQ, "w"), indent=1)
    print(json.dumps(out))
else:
    out = json.load(open(ARQ))
    oid = out["office_id"]
    for col in ("office_clients", "office_members", "office_cases", "case_events", "peca_questionarios", "consumos", "pecas"):
        DB[col].delete_many({"office_id": oid})
    DB.offices.delete_one({"office_id": oid})
    for d in out["docs"]:
        DB.documents.delete_one({"doc_id": d})
    for u in (out["uid"], out["o_uid"]):
        for col in ("servico_pedidos", "pecas", "notifications", "user_sessions", "documents", "peca_questionarios", "conferencias_motor", "lacunas_curadoria"):
            DB[col].delete_many({"user_id": u})
        DB.users.delete_one({"user_id": u})
    print("cleanup ok")
