"""Iter188 UI setup/cleanup. Uso: python ui_setup_iter188.py [setup|cleanup]  (tokens em /tmp/ui188.json)
setup: usuário TEST_ consumidor com assinatura Básico paga, relatorio-caso pago (sem documentos) e uma conferência pronta
       com resumo_cliente/tempo/cenarios/plano_acao (para /minhas-funcoes e /conferencia). Apaga só o que criou."""
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = Path("/tmp/ui188.json")
COLS = ("servico_pedidos", "documents", "conferences", "notifications", "ilim_pf_usos", "motor_resultados", "triages", "ai_custos", "credit_ledger")
now = lambda: datetime.now(timezone.utc)  # noqa: E731

if sys.argv[1] == "setup":
    uid = "TEST_u188ui_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_ UI188", "role": "user", "perfil_inicial": "consumidor",
                         "phone": "11999998888", "terms_accepted_at": now(), "created_at": now()})
    t = int(now().timestamp()) - 5
    tok = jwt.encode({"sub": uid, "iat": t, "exp": t + 7200}, os.environ["JWT_SECRET"], algorithm="HS256")
    db.servico_pedidos.insert_one({"pedido_id": "TEST_sp188_" + uuid.uuid4().hex[:8], "user_id": uid, "slug": "relatorio-caso", "nome": "TEST_ Relatório", "centavos": 2100,
                                   "forma": "PIX", "status": "pago", "paid_at": now(), "created_at": now()})
    db.servico_pedidos.insert_one({"pedido_id": "TEST_sp188_" + uuid.uuid4().hex[:8], "user_id": uid, "slug": "ilimitado-consumidor", "nome": "TEST_ Assinatura", "centavos": 4990,
                                   "forma": "PIX", "plano": "ilim_consumidor", "periodicidade": "mensal", "status": "pago", "paid_at": now(),
                                   "pago_ate": now() + timedelta(days=20), "created_at": now()})
    db.conferences.insert_one({"conf_id": "TEST_cf188_" + uuid.uuid4().hex[:6], "user_id": uid, "status": "pronto", "docs": ["cnis"], "created_at": now(), "done_at": now(),
                               "result": {"beneficio": "TEST_ Aposentadoria", "itens": [],
                                          "resumo_cliente": "TEST_ Você já tem tempo para pedir pela regra de pontos.",
                                          "tempo": {"reconhecido": "35 anos e 2 meses", "carencia": "420 meses", "regra_mais_proxima": "Pontos", "falta": "nada"},
                                          "cenarios": [{"nome": "Pedir agora", "resultado": "R$ 3.200"}, {"nome": "Esperar 1 ano", "resultado": "R$ 3.450"}],
                                          "plano_acao": [{"passo": "Conferir o CNIS", "detalhe": "Veja os vínculos"}, {"passo": "Pedir no Meu INSS", "detalhe": "Use a regra de pontos"}]}})
    F.write_text(json.dumps({"uid": uid, "tok": tok}))
    print(json.dumps({"uid": uid, "tok": tok}))
else:
    d = json.loads(F.read_text())
    for c in COLS:
        db[c].delete_many({"user_id": d["uid"]})
    print("user", d["uid"], db.users.delete_one({"user_id": d["uid"]}).deleted_count)
