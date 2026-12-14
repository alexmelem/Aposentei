# Iter270 UI/API setup: conta TEST (CPF+PIN) com simulacao-beneficio, revisao-beneficio e relatorio-caso-especial pagos + conta TEST sem pagamento.
# Uso: python ui_setup_iter270.py | leitura UID | te_erro UID | cleanup SUF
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

# leitura com CNIS (remunerações no formato MM/AAAA) para testar ja_no_cnis
LEITURA = {
    "sexo": "F", "nascimento": "1968-05-10", "tem_ctps": False,
    "tempo": {"cnis": {"tc": 12, "tc_ec": 12}, "com_carteira": {"tc": 12, "tc_ec": 12}, "so_carteira": None,
              "media_centavos": 300000, "corrigido_ate": None, "limitados_ao_teto": 0, "so_na_carteira_meses": 0},
    "vinculos": [{"empregador": "TEST Empresa Alfa", "inicio": "2020-01-01", "fim": "2020-12-31", "fonte": "cnis"}],
    "vinculos_cnis": [], "vinculos_ctps": [],
    "remuneracoes": [{"competencia": f"{m:02d}/2020", "valor": 3000.0} for m in range(1, 13)],
    "divergencias": [], "guias": None, "avisos_fim": [{"empregador": "TEST Empresa Alfa", "texto": "TEST sem data de saída"}],
}

if len(sys.argv) > 2 and sys.argv[1] == "leitura":
    l = dict(LEITURA, lido_em=datetime.now(timezone.utc).isoformat())
    print(DB.simulacoes.update_one({"user_id": sys.argv[2]}, {"$set": {"user_id": sys.argv[2], "leitura": l}}, upsert=True).acknowledged)
    sys.exit(0)

if len(sys.argv) > 2 and sys.argv[1] == "te_erro":
    te_id = f"te_TEST270{uuid.uuid4().hex[:6]}"
    DB.tempo_especial.insert_one({"te_id": te_id, "user_id": sys.argv[2], "office_id": None, "status": "erro",
                                  "erro": "O serviço de leitura por IA está sem saldo agora. Tente de novo mais tarde; nada foi cobrado.",
                                  "documentos": {"cnis": 1, "ctps": 1, "ppp": 1, "ltcat": 0}, "created_at": now})
    print(te_id)
    sys.exit(0)

if len(sys.argv) > 2 and sys.argv[1] == "cleanup":
    st = json.load(open(f"/tmp/iter270_{sys.argv[2]}.json"))
    for uid in (st["uid"], st["uid2"]):
        for c in ["user_sessions", "simulacoes", "revisoes_consumidor", "tempo_especial", "consultas"]:
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": st["pedidos"]}})
    print("cleaned", st["uid"], st["uid2"])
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


def conta(nome):
    r = requests.post(f"{B}/api/auth/pin/criar-conta", json={"cpf": cpf(), "nome": nome, "pin": "482913", "aceite": True})
    if r.status_code == 429:
        DB.contas_cpf_ip.delete_many({})
        r = requests.post(f"{B}/api/auth/pin/criar-conta", json={"cpf": cpf(), "nome": nome, "pin": "482913", "aceite": True})
    assert r.status_code == 200, r.text
    u = r.json()["user"]["user_id"]
    DB.users.update_one({"user_id": u}, {"$set": {"perfil_inicial": "anterior", "ia_consent_at": now, "phone": "11999990000"}})
    return u, r.json()["session_token"]


suf = uuid.uuid4().hex[:5].upper()
uid, tok = conta("TEST Guias Manual")
uid2, tok2 = conta("TEST Sem Pagamento")
DB.servico_pedidos.delete_many({"user_id": uid2})  # conta 2 sem nenhum serviço pago
peds = []
for slug in ["simulacao-beneficio", "revisao-beneficio", "relatorio-caso-especial"]:
    pid = f"sp_TEST270{suf}_{slug[:6]}"
    peds.append(pid)
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": slug, "status": "pago", "paid_at": now, "created_at": now,
                                   "centavos": 0, "forma": "teste", "teste_sem_cobranca": True})
out = {"suf": suf, "tok": tok, "uid": uid, "tok2": tok2, "uid2": uid2, "pedidos": peds}
json.dump(out, open(f"/tmp/iter270_{suf}.json", "w"))
print(json.dumps(out))
