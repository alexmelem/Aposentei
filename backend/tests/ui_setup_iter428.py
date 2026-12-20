# iter428 UI setup: assinante de escritório com créditos do mês esgotados (A) e com créditos sobrando (B). Uso: python ui_setup_iter428.py setup|clean
import os, sys, json, uuid
from datetime import datetime, timedelta, timezone
import jwt, requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env'); load_dotenv('/app/backend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
DB = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
F = "/tmp/iter428.json"


def _conta(esgotar: bool):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i428ui{uuid.uuid4().hex[:6]}"
    DB.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_i428 UI", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    h = {"Authorization": f"Bearer {tok}"}
    oid = requests.post(f"{API}/offices", headers=h, json={"name": "TEST_i428 Juridico UI", "kind": "escritorio"}, timeout=30).json()["office_id"]
    requests.post(f"{API}/espacos/ativo", headers=h, json={"office_id": oid}, timeout=30)
    DB.subscriptions.update_one({"office_id": oid}, {"$set": {"ilimitado": True, "status": "ativa", "plano": "ilim_escritorio", "pago_ate": now + timedelta(days=30), "TEST_i428": True}}, upsert=True)
    n = 8 if esgotar else 2
    DB.consumos.insert_many([{"office_id": oid, "key": f"leitura:TEST_i428_{uuid.uuid4().hex[:8]}", "servico": "leitura:TEST", "creditos": 0, "status": "ilimitado",
                              "custo_normal": 1 if i % 20 == 0 else 0, "at": now} for i in range(n * 20)])
    return {"uid": uid, "tok": tok, "oid": oid}


def setup():
    d = {"A": _conta(True), "B": _conta(False)}
    json.dump(d, open(F, "w"))
    print(json.dumps({k: {"uid": v["uid"], "oid": v["oid"]} for k, v in d.items()}))


def clean():
    d = json.load(open(F))
    for v in d.values():
        for col in ("office_members", "office_invites", "consumos", "motor_resultados", "motor_consultas", "credit_grants", "billing_orders", "subscriptions"):
            DB[col].delete_many({"office_id": v["oid"]})
        DB.offices.delete_one({"office_id": v["oid"]})
        for col in ("user_sessions", "notifications", "acesso_espaco_log", "assento_presenca", "motor_resultados", "consultas"):
            DB[col].delete_many({"user_id": v["uid"]})
        DB.users.delete_one({"user_id": v["uid"]})
    print("clean ok")


if __name__ == "__main__":
    {"setup": setup, "clean": clean}[sys.argv[1]]()
