# Iter274 setup/cleanup: usuário TEST_ com simulação (vínculos Metalúrgica + Escola), deficiência informada (não) e conferência pronta. Uso: python ui_setup_iter274.py setup|cleanup
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import jwt
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
F = "/tmp/ui274.json"
now = lambda: datetime.now(timezone.utc)  # noqa: E731

if sys.argv[1] == "setup":
    uid = "TEST_u274_" + uuid.uuid4().hex[:6]
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_ It274", "role": "user", "perfil_inicial": "anterior", "sexo": "M",
                         "deficiencia": {"tem": False}, "phone": "11999998888", "terms_accepted_at": now(), "ia_consent_at": now(), "created_at": now(), "onboarding_done": True})
    ent = {"sexo": "M", "nascimento": "1966-12-11", "tc_anos": 35, "tc_meses": 0, "tc_ec_anos": 29, "tc_ec_meses": 10, "media_centavos": 500000, "categoria": "geral"}
    db.simulacoes.insert_one({"user_id": uid, "entrada": ent, "resultado": {"regras": [{"nome": "TEST"}]},
                              "leitura": {"vinculos": [{"empregador": "TEST Metalurgica Alfa", "inicio": "1990-01-01", "fim": "2005-06-30"},
                                                       {"empregador": "TEST ESCOLA ESTADUAL", "inicio": "2006-01-01", "fim": "2024-12-31"}]}, "created_at": now()})
    cid = "TEST_cf_" + uuid.uuid4().hex[:8]
    db.conferences.insert_one({"conf_id": cid, "user_id": uid, "status": "pronto", "docs": ["cnis"], "created_at": now(), "done_at": now(),
                               "result": {"beneficio": "TEST Aposentadoria", "itens": [{"requisito": "TEST Carência", "situacao": "Cumprido", "documentos": []}], "conclusao": "TEST"}})
    t = int(now().timestamp()) - 5
    tok = jwt.encode({"sub": uid, "iat": t, "exp": t + 7200}, os.environ["JWT_SECRET"], algorithm="HS256")
    json.dump({"uid": uid, "cid": cid, "tok": tok}, open(F, "w"))
    open("/tmp/tok274", "w").write(tok)
    print("setup", uid, cid)
else:
    d = json.load(open(F))
    db.tempo_tipos.delete_many({"user_id": d["uid"]})
    db.conferences.delete_one({"conf_id": d["cid"], "user_id": d["uid"]})
    db.simulacoes.delete_one({"user_id": d["uid"]})
    db.documents.delete_many({"user_id": d["uid"]})
    db.notifications.delete_many({"user_id": d["uid"]})
    db.users.delete_one({"user_id": d["uid"]})
    print("cleaned", d["uid"])
