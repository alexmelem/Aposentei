# Iter269 UI setup: conta TEST (CPF+PIN) com simulacao-beneficio e revisao-beneficio pagos e um CNIS em Meus documentos.
# Uso: python ui_setup_iter269.py | leitura UID | revisao UID | cleanup SUF
import json
import os
import random
import sys
import uuid
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
B = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
now = datetime.now(timezone.utc)

LEITURA = {
    "sexo": "F", "nascimento": "1968-05-10", "tem_ctps": False,
    "tempo": {"cnis": {"tc": 300, "tc_ec": 280}, "com_carteira": {"tc": 300, "tc_ec": 280}, "so_carteira": None,
              "media_centavos": 350000, "corrigido_ate": None, "limitados_ao_teto": 0, "so_na_carteira_meses": 0},
    "vinculos": [{"empregador": "TEST Empresa Alfa", "inicio": "2000-01-01", "fim": "2024-12-31"}],
    "vinculos_cnis": [], "vinculos_ctps": [],
    "remuneracoes": [{"competencia": "2024-12", "centavos": 350000}],
    "divergencias": [], "guias": None, "avisos_fim": [],
}

if len(sys.argv) > 2 and sys.argv[1] == "leitura":
    l = dict(LEITURA, lido_em=datetime.now(timezone.utc).isoformat())
    print(DB.simulacoes.update_one({"user_id": sys.argv[2]}, {"$set": {"user_id": sys.argv[2], "leitura": l}}, upsert=True).acknowledged)
    sys.exit(0)

if len(sys.argv) > 2 and sys.argv[1] == "reset":  # apaga a leitura/revisão da conta TEST (só dela)
    print(DB.simulacoes.delete_many({"user_id": sys.argv[2]}).deleted_count, DB.revisoes_consumidor.delete_many({"user_id": sys.argv[2]}).deleted_count)
    sys.exit(0)

if len(sys.argv) > 2 and sys.argv[1] == "revisao":
    res = {"resumo": "TEST Encontramos 1 indício de revisão.", "beneficio": "Aposentadoria", "dib": "2020-01-01", "inconclusivo": False,
           "itens": [{"id": "vida_toda", "rotulo": "Há indício", "situacao": "indicio", "hipotese": "Revisão da vida toda", "motivo": "TEST motivo", "trecho": "", "faltam": []}],
           "proximos": ["Juntar a carta de concessão."], "linha_juridica": "Documento de apoio."}
    print(DB.revisoes_consumidor.update_one({"user_id": sys.argv[2]}, {"$set": {"user_id": sys.argv[2], "status": sys.argv[3] if len(sys.argv) > 3 else "pronto",
                                                                              "inicio": datetime.now(timezone.utc), **({"resultado": res} if (sys.argv[3] if len(sys.argv) > 3 else "pronto") == "pronto" else {})}}, upsert=True).acknowledged)
    sys.exit(0)

if len(sys.argv) > 2 and sys.argv[1] == "cleanup":
    st = json.load(open(f"/tmp/iter269_{sys.argv[2]}.json"))
    uid = st["uid"]
    for c in ["user_sessions", "simulacoes", "revisoes_consumidor"]:
        DB[c].delete_many({"user_id": uid})
    DB.documents.delete_one({"doc_id": st["doc_id"]})
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": st["pedidos"]}})
    DB.users.delete_one({"user_id": uid})
    print("cleaned", uid)
    sys.exit(0)


def cpf():
    while True:
        n = [random.randint(0, 9) for _ in range(9)]
        for _ in range(2):
            d = (sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1))) * 10) % 11
            n.append(0 if d == 10 else d)
        c = "".join(map(str, n))
        if len(set(c)) > 1 and not DB.users.find_one({"cpf": c}):
            return c


suf = uuid.uuid4().hex[:5].upper()
cp = cpf()
r = requests.post(f"{B}/api/auth/pin/criar-conta", json={"cpf": cp, "nome": "TEST Leitura Polling", "pin": "482913", "aceite": True})
assert r.status_code == 200, r.text
uid, tok = r.json()["user"]["user_id"], r.json()["session_token"]
DB.users.update_one({"user_id": uid}, {"$set": {"perfil_inicial": "anterior", "ia_consent_at": now, "phone": "11999990000"}})
peds = []
for slug in ["simulacao-beneficio", "revisao-beneficio"]:
    pid = f"sp_TEST269{suf}_{slug[:3]}"
    peds.append(pid)
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": slug, "status": "pago", "paid_at": now, "created_at": now,
                                   "centavos": 0, "forma": "teste", "teste_sem_cobranca": True})
doc_id = f"doc_TEST269{suf.lower()}"
DB.documents.insert_one({"doc_id": doc_id, "user_id": uid, "kind": "cnis", "filename": "TEST_cnis.pdf", "storage_path": "", "size": 1000,
                         "content_type": "application/pdf", "created_at": now, "analysis": None})
out = {"suf": suf, "tok": tok, "uid": uid, "cpf": cp, "doc_id": doc_id, "pedidos": peds}
json.dump(out, open(f"/tmp/iter269_{suf}.json", "w"))
print(json.dumps(out))
