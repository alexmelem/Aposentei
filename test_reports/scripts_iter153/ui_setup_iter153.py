"""Prepara conta TEST para a UI iter153 (senha esquecida + entrega ao RH). Uso: python ui_setup_iter153.py [cleanup <uid> <ppp>]"""
import io
import json
import sys
import uuid
from datetime import datetime, timedelta, timezone

sys.path.insert(0, "/app/backend/tests")
sys.path.insert(0, "/app/backend")
import conftest  # noqa: F401,E402
import requests  # noqa: E402
from test_iter153_carne_senha_entrega_rh import BASE, DB, _pdf, reset_hash  # noqa: E402
from test_iter151_teto_carta_assinada import assinado_pyhanko, CONF  # noqa: E402

if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    uid, ppp = sys.argv[2], sys.argv[3]
    DB.ppp_analyses.delete_many({"ppp_id": ppp, "user_id": uid})
    for c in ("cartas_entregas", "pin_reset_codes", "user_sessions", "notifications"):
        DB[c].delete_many({"user_id": uid})
    DB.users.delete_one({"user_id": uid})
    print("cleaned")
    sys.exit()

suf = uuid.uuid4().hex[:6]
r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_ui153_{suf}@exemplo.com", "password": "Teste123!", "name": "TEST UI153 Maria", "accept_terms": True}, timeout=30)
r.raise_for_status()
j = r.json()
uid, h = j["user"]["user_id"], {"Authorization": f"Bearer {j['session_token']}"}
cpf = DB.users.find_one({"user_id": uid})["cpf"]
t = datetime.now(timezone.utc)
DB.pin_reset_codes.insert_one({"user_id": uid, "code_hash": reset_hash("123456"), "created_at": t + timedelta(minutes=5), "expires_at": t + timedelta(minutes=20), "used_at": None, "tentativas": 0})
ppp = f"ppp_test{uuid.uuid4().hex[:8]}"
DB.ppp_analyses.insert_one({"ppp_id": ppp, "analysis_id": ppp, "user_id": uid, "status": "liberado", "conferencia": CONF, "files": ["TEST.pdf"], "value": 300.0, "created_at": t})
signed = assinado_pyhanko(_pdf(["TEST Carta UI153", "Pedido de correcao do PPP."]))
r = requests.post(f"{BASE}/ppp/carta-correcao/assinada", data={"ppp_id": ppp}, files={"file": ("c.pdf", signed, "application/pdf")}, headers=h, timeout=30)
print(json.dumps({"uid": uid, "cpf": cpf, "ppp": ppp, "assinada": r.status_code}))
