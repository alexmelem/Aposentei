"""Iter249 UI setup: usuário TEST_ consumidor com relatorio-caso-especial e simulacao-beneficio pagos (sem cobrança real). Uso: setup|cleanup (ids em /tmp/ui249.json)."""
import json, os, sys, uuid
from datetime import datetime, timezone
from pathlib import Path
import jwt
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = Path("/tmp/ui249.json")
if sys.argv[1] == "setup":
    n = datetime.now(timezone.utc)
    uid = "TEST_u249ui_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_ It249 UI", "role": "user", "perfil_inicial": "anterior",
                         "phone": "11999998888", "terms_accepted_at": n, "ia_consent_at": n, "created_at": n, "private_app_ack_at": n, "terms_ack_at": n,
                         "terms_ack_version": "2026-11-v7", "quiz_perfil_consumidor": {"feito": True}})
    peds = []
    for sl in sys.argv[2:] or ("relatorio-caso-especial", "simulacao-beneficio"):
        pid = "TEST_pd249_" + uuid.uuid4().hex[:8]
        db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": sl, "nome": sl, "centavos": 100, "status": "pago", "created_at": n, "paid_at": n, "teste_sem_cobranca": True})
        peds.append(pid)
    t = int(n.timestamp()) - 5
    tok = jwt.encode({"sub": uid, "iat": t, "exp": t + 14400}, os.environ["JWT_SECRET"], algorithm="HS256")
    F.write_text(json.dumps({"uid": uid, "peds": peds, "tok": tok}))
    print(json.dumps({"uid": uid, "tok": tok}))
else:
    d = json.loads(F.read_text())
    for p in d["peds"]:
        db.servico_pedidos.delete_one({"pedido_id": p})
    for c in ("documents", "tempo_especial", "relatorios", "notifications", "ai_custos", "acesso_sessoes", "simulacoes", "ilim_pf_usos"):
        db[c].delete_many({"user_id": d["uid"]})
    print(db.users.delete_one({"user_id": d["uid"]}).deleted_count)
