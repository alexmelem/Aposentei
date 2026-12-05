"""UI setup iter131: consumidor TEST_ pago (recurso-negativa 1º grau) com cnis+carta_inss, SEM peça (o questionário monta).
`debug` gera uma peça sem questionário e mostra onde aparecem códigos internos; `sem_peca` apaga as peças deste usuário;
`cleanup` apaga só o que foi criado (ids em /tmp/it131_ui.json)."""
import json, os, re, sys, uuid
from datetime import datetime, timezone
import requests
sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB
ARQ = "/tmp/it131_ui.json"
CODE = re.compile(r"\b(PR|CF|BE|PAR|D|AL)-\d{2}\b")
cmd = (sys.argv[1:] or ["setup"])[0]

if cmd == "setup":
    email = f"test_it131ui_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "TEST_senha123", "name": "TEST_ It131 UI", "phone": "11987654321", "accept_terms": True}, timeout=30)
    r.raise_for_status()
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    uid = r.json()["user"]["user_id"]
    requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=h, timeout=30)
    requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30)
    out = {"email": email, "uid": uid, "token": r.json()["session_token"], "docs": [], "pedidos": []}
    pid = f"TEST_pd_{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "recurso-negativa", "status": "pago", "created_at": datetime.now(timezone.utc)})
    out["pedidos"].append(pid)
    for k in ("cnis", "carta_inss"):
        did = f"TEST_doc_{uuid.uuid4().hex[:8]}"
        DB.documents.insert_one({"doc_id": did, "user_id": uid, "kind": k, "filename": f"TEST_{k}.pdf", "deleted_at": None, "created_at": datetime.now(timezone.utc)})
        out["docs"].append(did)
    json.dump(out, open(ARQ, "w"), indent=1)
    print(email)
else:
    out = json.load(open(ARQ))
    uid = out["uid"]
    if cmd == "debug":
        h = {"Authorization": f"Bearer {out['token']}"}
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "relato": "TEST_ Recebi a carta de indeferimento em 10/11/2026. Trabalhei na roça de 1990 a 2005."}, headers=h, timeout=280)
        print(r.status_code)
        p = r.json()
        for k, v in p.items():
            s = json.dumps(v, ensure_ascii=False)
            for m in CODE.finditer(s):
                print("CAMPO", k, "->", s[max(0, m.start() - 120): m.end() + 40])
    elif cmd == "sem_peca":
        for pid in DB.pecas.distinct("peca_id", {"user_id": uid}):
            DB.peca_downloads.delete_many({"peca_id": pid})
        DB.pecas.delete_many({"user_id": uid})
    elif cmd == "cleanup":
        for d in out["docs"]:
            DB.documents.delete_one({"doc_id": d})
        DB.servico_pedidos.delete_many({"user_id": uid})
        for pid in DB.pecas.distinct("peca_id", {"user_id": uid}):
            DB.peca_downloads.delete_many({"peca_id": pid})
        for c in ("pecas", "lacunas_curadoria", "conferencias_motor", "notifications", "user_sessions", "documents", "peca_sugestoes", "peca_questionarios"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    print(cmd, "ok")
