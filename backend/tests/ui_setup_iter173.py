"""Iter173 UI: cria dono TEST_ de espaço contábil (sem CPF) direto no banco e apaga pelo id. Uso: python ui_setup_iter173.py criar|apagar <uid> <oid>"""
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import iter169_seed as seed  # noqa: E402

if sys.argv[1] == "criar":
    from server import make_jwt, TERMS_VERSION
    uid, oid, now = f"user_{uuid.uuid4().hex[:12]}", f"of_TEST{uuid.uuid4().hex[:8]}", datetime.now(timezone.utc)
    seed.db.users.insert_one({"user_id": uid, "email": f"{uid}@example.com", "name": "TEST_ Contador UI173", "provider": "email", "perfil": "contabil", "created_at": now,
                              "terms_accepted_at": now, "terms_version": TERMS_VERSION, "last_login_at": now})
    seed.db.offices.insert_one({"office_id": oid, "name": "TEST_ Contábil UI173", "kind": "contabil", "owner_user_id": uid, "active": True, "created_at": now})
    seed.db.office_members.insert_one({"office_id": oid, "user_id": uid, "email": f"{uid}@example.com", "role": "proprietario", "status": "ativo", "created_at": now})
    seed.db.credit_grants.insert_one({"grant_id": f"gr_TEST_{oid}", "office_id": oid, "tipo": "compra", "prioridade": 2, "concedido": 20, "bonus": 0, "quantidade": 20,
                                      "valor_pago": 0.0, "origem": "TEST_", "ativo": True, "expira_em": None, "paid_at": now, "at": now})
    print(json.dumps({"uid": uid, "oid": oid, "tok": make_jwt(uid)}))
else:
    uid, oid = sys.argv[2], sys.argv[3]
    for col in ("folha_empresas", "folha_funcionarios", "folha_competencias"):
        seed.db[col].delete_many({"office_id": oid})
    seed.apagar(uid, [oid])
    print("apagado", uid, oid)
