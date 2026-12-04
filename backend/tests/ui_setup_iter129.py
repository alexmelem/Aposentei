"""UI setup iter129: consumidor TEST_ com questionário plantado no passo 'atrasados', 2 donos TEST_ contábeis sem espaço,
consumidor TEST_ pago (recurso-negativa) com peça gerada. `cleanup` apaga só pelos ids gravados em /tmp/it129_setup.json."""
import json, os, sys, uuid
from datetime import datetime, timezone
import requests
sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB
ARQ = "/tmp/it129_setup.json"


def signup(tag, perfil):
    email = f"test_it129ui_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": f"TEST_ {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    r.raise_for_status()
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": perfil}, headers=h, timeout=30)
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    return email, r.json()["user"]["user_id"], h


if (sys.argv[1:] or ["setup"])[0] == "cleanup":
    d = json.load(open(ARQ))
    for x in d["docs"]:
        DB.documents.delete_one({"doc_id": x})
    for x in d["pedidos"]:
        DB.servico_pedidos.delete_one({"pedido_id": x})
    for x in d["quizzes"]:
        DB.quizzes.delete_one({"quiz_id": x})
    for uid in d["users"]:
        for oid in DB.offices.distinct("office_id", {"owner_user_id": uid}):
            for c in ("office_clients", "office_members", "office_cases", "case_events", "cobrancas", "office_wallet"):
                DB[c].delete_many({"office_id": oid})
            DB.offices.delete_one({"office_id": oid})
        for pid in DB.pecas.distinct("peca_id", {"user_id": uid}):
            DB.peca_downloads.delete_many({"peca_id": pid})
        for c in ("pecas", "lacunas_curadoria", "conferencias_motor", "peca_sugestoes", "registros_declarados", "user_sessions", "acesso_sessoes", "quizzes", "triages", "drive_analyses"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    print("cleanup ok")
else:
    out = {"users": [], "docs": [], "pedidos": [], "quizzes": []}
    out["quiz"], uid, _ = signup("quiz", "consumidor")
    out["users"].append(uid)
    qid = f"TEST_qz_{uuid.uuid4().hex[:8]}"
    hist = [{"q": "Você sofreu um acidente que deixou sequela?", "a": "sim"}, {"q": "Aconteceu no trabalho?", "a": "sim"},
            {"q": "A empresa emitiu a CAT?", "a": "sim"}, {"q": "Recebeu auxílio-doença na época?", "a": "sim"},
            {"q": "Esse auxílio-doença já terminou?", "a": "sim"}, {"q": "Tem laudo mostrando a sequela?", "a": "sim"}]
    DB.quizzes.insert_one({"quiz_id": qid, "user_id": uid, "guest_hash": None, "dados": {}, "history": hist,
                           "current": {"tipo": "atrasados", "texto": "Em que mês e ano terminou o auxílio-doença?"}, "created_at": datetime.now(timezone.utc)})
    out["quizzes"].append(qid)
    out["quiz_id"] = qid
    for tag in ("cont1", "cont2"):
        out[tag], uidc, _ = signup(tag, "contabil")
        out["users"].append(uidc)
    out["pago"], uidp, hp = signup("pago", "consumidor")
    out["users"].append(uidp)
    pid = f"TEST_pd_{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uidp, "slug": "recurso-negativa", "status": "pago", "created_at": datetime.now(timezone.utc)})
    out["pedidos"].append(pid)
    for kind in ("cnis", "carta_inss"):
        did = f"TEST_doc_{uuid.uuid4().hex[:8]}"
        DB.documents.insert_one({"doc_id": did, "user_id": uidp, "kind": kind, "filename": f"TEST_{kind}.pdf", "deleted_at": None, "created_at": datetime.now(timezone.utc)})
        out["docs"].append(did)
    json.dump(out, open(ARQ, "w"), indent=1)
    r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "relato": "TEST_ Recebi a carta de indeferimento em 10/11/2026. Trabalhei na roça de 1990 a 2000 com meu pai."}, headers=hp, timeout=300)
    out["peca_status"] = r.status_code
    out["peca_id"] = r.json().get("peca_id") if r.status_code == 200 else None
    json.dump(out, open(ARQ, "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("quiz", "quiz_id", "cont1", "cont2", "pago", "peca_status", "peca_id")}))
