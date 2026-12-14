# Iter276 UI setup/cleanup: usuário TEST_ (base iter274) + serviços simulação/revisão/pagamentos/tempo especial liberados (isento) + resultados de revisão e pagamentos + CNIS enviado. Uso: python ui_setup_iter276.py setup|cleanup
import json, os, sys, subprocess, uuid
from datetime import datetime, timezone
import requests
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv('/app/frontend/.env'); load_dotenv('/app/backend/.env')
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
now = lambda: datetime.now(timezone.utc)  # noqa: E731
SLUGS = ["simulacao-beneficio", "revisao-beneficio", "pagamento-nao-recebido", "relatorio-caso-especial"]
F = "/tmp/ui276.json"
if sys.argv[1] == "setup":
    subprocess.run(["python", "/app/backend/tests/ui_setup_iter274.py", "setup"], check=True)
    d = json.load(open("/tmp/ui274.json")); uid = d["uid"]
    s = requests.Session(); s.headers.update({"Authorization": f"Bearer {d['tok']}"})
    print("ack", s.post(f"{API}/me/private-ack", timeout=30).status_code)
    d["pedidos"] = []
    for sl in SLUGS:
        pid = "TEST_ped_" + uuid.uuid4().hex[:8]; d["pedidos"].append(pid)
        db.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": sl, "status": "pago", "isento": True, "centavos": 0, "forma": "isento", "paid_at": now(), "created_at": now()})
    longo = "TEST motivo longo: " + "o valor inicial foi calculado sem considerar todos os salários de contribuição informados no CNIS, o que pode reduzir a média e o benefício; " * 3
    db.revisoes_consumidor.insert_one({"user_id": uid, "status": "pronto", "resultado": {"em": now().isoformat(), "indicios": 1, "beneficio": "TEST Aposentadoria por idade", "dib": "01/02/2020",
        "resumo": "TEST Há 1 ponto que pode aumentar o benefício.", "proximos": ["TEST pedir a revisão"],
        "itens": [{"id": "t1", "rotulo": "Indício a favor", "situacao": "indicio", "hipotese": "TEST Revisão da vida toda", "motivo": longo, "trecho": "TEST_TRECHO_NAO_DEVE_APARECER"},
                  {"id": "t2", "rotulo": "Falta documento", "situacao": "precisa_documento", "hipotese": "TEST Atividade especial", "motivo": "TEST falta o PPP", "trecho": "TEST_TRECHO2", "faltam": [{"tipo": "ppp", "nome": "PPP", "kind": "ppp"}]}]}})
    db.pagamentos_consumidor.insert_one({"user_id": uid, "resultado": {"periodo": "01/2023 a 12/2024", "resumo": "TEST 1 mês sem pagamento.", "beneficio": "TEST Aposentadoria",
        "achados": [{"tipo": "sem_pagamento", "texto": "TEST 03/2024 sem crédito no extrato."}], "proximos": ["TEST pedir o pagamento"]}})
    r = s.post(f"{API}/upload", files={"file": ("TEST_cnis.pdf", b"%PDF-1.4 TEST", "application/pdf")}, data={"kind": "cnis"}, timeout=60); print("cnis", r.status_code)
    json.dump(d, open(F, "w")); print("setup276", uid)
else:
    d = json.load(open(F)); uid = d["uid"]
    db.servico_pedidos.delete_many({"user_id": uid, "pedido_id": {"$in": d["pedidos"]}})
    if d.get("te_id"):
        db.tempo_especial.delete_one({"te_id": d["te_id"], "user_id": uid})
    db.simulacoes.delete_many({"user_id": uid})
    for c in ("revisoes_consumidor", "pagamentos_consumidor", "docs_aceites", "relatorios", "simulacoes_consumidor"):
        db[c].delete_many({"user_id": uid})
    subprocess.run(["python", "/app/backend/tests/ui_setup_iter274.py", "cleanup"], check=True)
