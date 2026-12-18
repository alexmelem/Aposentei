# Conta Digital (BaaS) UI/HTTP test setup: owner office (via ui_setup_iter387_modelos) + member 'advogado'; seed/unseed fake baas_contas & baas_transacoes
# usage: python ui_setup_baas.py setup | seed APPROVED|PENDING | unseed | clean
import os, sys, json, uuid, subprocess, secrets
from datetime import datetime, timedelta, timezone
import jwt
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = "/tmp/baas_ui.json"
HERE = os.path.dirname(os.path.abspath(__file__))


def enc_fake(oid):
    sys.path.insert(0, "/app/backend")
    import server as S
    n = secrets.token_bytes(12)
    return n + S._fin_aes().encrypt(n, b"$aact_TEST_FAKE_KEY", ("baas:" + oid).encode())


cmd = sys.argv[1]
if cmd == "setup":
    subprocess.run([sys.executable, os.path.join(HERE, "ui_setup_iter387_modelos.py"), "setup"], check=True)
    d = json.load(open("/tmp/iter387.json"))
    now = datetime.now(timezone.utc)
    mid = f"user_TEST_baasm{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": mid, "email": f"{mid.lower()}@exemplo.com", "name": "TEST_baas Membro", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    db.office_members.insert_one({"office_id": d["office_id"], "user_id": mid, "email": f"{mid.lower()}@exemplo.com", "role": "advogado", "status": "ativo", "created_at": now})
    mtok = jwt.encode({"sub": mid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    json.dump({**d, "member_id": mid, "member_token": mtok}, open(ST, "w"))
    print("ok", d["office_id"])
elif cmd == "seed":
    d = json.load(open(ST)); oid = d["office_id"]; now = datetime.now(timezone.utc)
    db.baas_contas.delete_many({"office_id": oid})
    db.baas_contas.insert_one({"office_id": oid, "asaas_id": "acc_TEST", "wallet_id": "wal_TEST", "enc": enc_fake(oid), "tipo": "PJ", "nome": "TEST Empresa",
                               "status": sys.argv[2], "documentos": [{"id": "d1", "titulo": "Selfie", "descricao": "", "status": "PENDING", "url": "https://example.com"}]})
    db.baas_transacoes.delete_many({"office_id": oid})
    rows = [("COBRANCA", "PIX", "RECEIVED", 100), ("COBRANCA", "BOLETO", "OVERDUE", 50), ("COBRANCA", "CREDIT_CARD", "PENDING", 70), ("TRANSFERENCIA", "TED", "DONE", 30), ("TRANSFERENCIA", "PIX", "FAILED", 20)]
    for i, (t, f, s, v) in enumerate(rows):
        db.baas_transacoes.insert_one({"office_id": oid, "tipo": t, "asaas_id": f"TEST_tx{i}", "forma": f, "valor": v, "status": s, "descricao": "TEST", "contraparte": "TEST Fulano", "em": now - timedelta(hours=i)})
    print("seeded", sys.argv[2])
elif cmd == "unseed":
    d = json.load(open(ST)); oid = d["office_id"]
    for c in ("baas_contas", "baas_transacoes", "baas_previas"):
        db[c].delete_many({"office_id": oid})
    print("unseeded")
else:
    d = json.load(open(ST)); oid = d["office_id"]
    for c in ("baas_contas", "baas_transacoes", "baas_previas"):
        db[c].delete_many({"office_id": oid})
    db.users.delete_one({"user_id": d["member_id"]})
    subprocess.run([sys.executable, os.path.join(HERE, "ui_setup_iter387_modelos.py"), "clean"], check=True)
    print("clean")
