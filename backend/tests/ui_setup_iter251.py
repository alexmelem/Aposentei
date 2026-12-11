"""Iter251 UI setup: reaproveita ui_setup_iter249 (usuário TEST_ consumidor com relatorio-caso-especial pago) e planta um tempo_especial pronto
com parecer técnico + uma conferência pronta (sem IA). Também um escritório TEST_ (kind escritorio, dono role=admin, isento). Uso: setup|cleanup."""
import json, os, subprocess, sys, uuid
from datetime import datetime, timezone
from pathlib import Path
import jwt
from dotenv import load_dotenv
from pymongo import MongoClient
sys.path.insert(0, "/app/backend")
import criterios as crit  # noqa: E402
import tempo_especial as te  # noqa: E402
load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = Path("/tmp/ui249.json")
F2 = Path("/tmp/ui251.json")
S = "/app/backend/tests/ui_setup_iter249.py"
if sys.argv[1] == "setup":
    print(subprocess.check_output([sys.executable, S, "setup"]).decode().strip())
    d = json.loads(F.read_text())
    n = datetime.now(timezone.utc)
    pa = {"ementa": "TEST_ EMENTA UI", "relatorio": "TEST_ RELATORIO UI", "fundamentacao": ["TEST_ FUND UI"], "conclusao": "TEST_ CONCL UI",
          "ressalvas": ["TEST_ RESSALVA UI"], "tipo": "tecnico", "aviso": te.AVISO_PARECER_TEC}
    tid = "TEST_te251ui_" + uuid.uuid4().hex[:6]
    db.tempo_especial.insert_one({"te_id": tid, "user_id": d["uid"], "office_id": None, "status": "pronto", "created_at": n, "documentos": {"cnis": 1, "ppp": 1},
                                  "resultado": {"segurado": "TEST_ JOAO", "conclusao": {"possibilidade": "Possível", "fundamento": "TEST_"}, "cumpridos": 1, "nao_cumpridos": 0,
                                                "itens": [{"requisito": "TEST_ req", "documento": "PPP", "base_legal": "", "situacao": "Cumprido"}], "aviso": "TEST_", "parecer": pa}})
    cid = "TEST_conf251ui_" + uuid.uuid4().hex[:6]
    db.conferences.insert_one({"conf_id": cid, "user_id": d["uid"], "status": "pronto", "created_at": n, "docs": ["cnis"],
                               "result": {"beneficio": "TEST_ Aposentadoria", "itens": [{"requisito": "TEST_ item", "situacao": "Cumprido", "detalhe": "x"}],
                                          "conclusao": "TEST_ conclusao conf", "criterios": crit.normalizar(crit.lista({"cnis"}, "conferencia"), [])}})
    ouid = "TEST_u251off_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": ouid, "email": f"{ouid.lower()}@exemplo.com", "name": "TEST_ It251 Adv", "role": "admin", "perfil_inicial": "anterior",
                         "phone": "11999998888", "terms_accepted_at": n, "ia_consent_at": n, "created_at": n, "private_app_ack_at": n, "terms_ack_at": n,
                         "terms_ack_version": "2026-11-v7"})
    oid = "TEST_of251ui_" + uuid.uuid4().hex[:6]
    db.offices.insert_one({"office_id": oid, "name": "TEST_ Esc 251", "kind": "escritorio", "owner_user_id": ouid, "active": True, "created_at": n})
    db.office_members.insert_one({"office_id": oid, "user_id": ouid, "email": f"{ouid.lower()}@exemplo.com", "role": "proprietario", "status": "ativo", "created_at": n})
    t = int(n.timestamp()) - 5
    otok = jwt.encode({"sub": ouid, "iat": t, "exp": t + 14400}, os.environ["JWT_SECRET"], algorithm="HS256")
    F2.write_text(json.dumps({"te": tid, "conf": cid, "ouid": ouid, "oid": oid, "otok": otok}))
    print(json.dumps({"te": tid, "conf": cid, "oid": oid}))
else:
    d2 = json.loads(F2.read_text())
    db.conferences.delete_one({"conf_id": d2["conf"]})
    db.tempo_especial.delete_one({"te_id": d2["te"]})
    for c in ("offices", "office_members", "tempo_especial"):
        db[c].delete_many({"office_id": d2["oid"]})
    for c in ("tempo_especial", "notifications", "ai_custos", "acesso_sessoes", "acesso_espaco_log", "ia_consumo"):
        db[c].delete_many({"user_id": d2["ouid"]})
    db.users.delete_one({"user_id": d2["ouid"]})
    print(subprocess.check_output([sys.executable, S, "cleanup"]).decode().strip())
