# Iter188: assinatura do consumidor não pode aceitar o ciclo trimestral (saiu da venda). Usuário TEST_ sem CPF: sem cobrança real.
import os
import uuid
from datetime import datetime, timezone

import jwt
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]


def test_pf_trimestral_recusado():
    uid = "TEST_u188t_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_ trimestral", "role": "user", "perfil_inicial": "consumidor",
                         "terms_accepted_at": datetime.now(timezone.utc), "created_at": datetime.now(timezone.utc)})
    t = int(datetime.now(timezone.utc).timestamp()) - 5
    tok = jwt.encode({"sub": uid, "iat": t, "exp": t + 3600}, os.environ["JWT_SECRET"], algorithm="HS256")
    try:
        r = requests.post(f"{API}/consumidor/ilimitado/pedido", json={"plano": "ilim_consumidor", "ciclo": "trimestral", "forma": "PIX"},
                          headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        print(r.status_code, r.text[:300])
        assert r.status_code in (400, 422) and "cpf_obrigatorio" not in r.text, "trimestral deveria ser recusado antes do CPF: " + r.text[:300]
    finally:
        db.servico_pedidos.delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid})
