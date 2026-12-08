"""Iter190 UI: planta dados TEST_ para o admin equipe (seed) e apaga por id (clean)."""
import os, sys, json, requests
from datetime import datetime, timezone
from dotenv import load_dotenv; load_dotenv("/app/backend/.env"); load_dotenv("/app/frontend/.env")
from pymongo import MongoClient
sys.path.insert(0, "/app/backend/tests")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
UID = DB.users.find_one({"email": "equipe@inssfacil.com"})["user_id"]
ST = "/tmp/iter190_seed.json"
if sys.argv[1] == "seed":
    tok = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}).json()["session_token"]
    from test_iter159_planejamento_portaria_base_legal import DADOS
    r = requests.post(f"{BASE}/motores/isencao-ir-doenca-grave", json={"dados": DADOS["isencao-ir-doenca-grave"]}, headers={"Authorization": f"Bearer {tok}"}).json()
    DB.revisoes_consumidor.insert_one({"user_id": UID, "status": "pronto", "resultado": {"beneficio": "TEST Aposentadoria", "dib": "01/01/2020", "resumo": "TEST resumo revisão", "linha_juridica": "TEST",
        "itens": [{"id": "h1", "hipotese": "H1", "rotulo": "Possível", "situacao": "possivel", "motivo": "TEST motivo", "trecho": "", "faltam": []}], "proximos": ["TEST juntar a CTPS"]}})
    DB.pagamentos_consumidor.insert_one({"user_id": UID, "resultado": {"beneficio": "TEST", "periodo": "01/2026", "resumo": "TEST resumo pagamentos", "achados": [{"tipo": "sem_pagamento", "texto": "TEST mês sem pagamento"}], "como_pedir": ["TEST pedir no Meu INSS"]}})
    cid = "conf_TEST_iter190"
    DB.conferences.insert_one({"conf_id": cid, "user_id": UID, "docs": ["cnis"], "status": "pronto", "created_at": datetime.now(timezone.utc),
        "result": {"beneficio": "TEST Aposentadoria", "conclusao": "TEST", "itens": [{"requisito": "TEST Tempo especial", "situacao": "Não cumprido", "como_corrigir": "TEST pedir PPP corrigido", "documentos": []}]}})
    json.dump({"rid": r.get("rid"), "cid": cid}, open(ST, "w")); print("seeded", r.get("rid"), len(r.get("roteiro", [])))
else:
    s = json.load(open(ST))
    print(DB.motor_resultados.delete_one({"rid": s["rid"]}).deleted_count, DB.revisoes_consumidor.delete_one({"user_id": UID, "resultado.resumo": "TEST resumo revisão"}).deleted_count,
          DB.pagamentos_consumidor.delete_one({"user_id": UID, "resultado.resumo": "TEST resumo pagamentos"}).deleted_count, DB.conferences.delete_one({"conf_id": s["cid"]}).deleted_count)
