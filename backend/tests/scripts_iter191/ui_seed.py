"""Iter191 UI: planta dados TEST_ para o admin equipe (como 'Usuário') e apaga por id (clean). Sem cobrança real (pedidos só no banco)."""
import os, sys, json, requests, uuid
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv; load_dotenv("/app/backend/.env"); load_dotenv("/app/frontend/.env")
from pymongo import MongoClient
sys.path.insert(0, "/app/backend/tests")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
UID = DB.users.find_one({"email": "equipe@inssfacil.com"})["user_id"]
ST = "/tmp/iter191_seed.json"
SLUGS = ("isencao-ir-doenca-grave", "revisao-beneficio", "pagamento-nao-recebido", "ilimitado-consumidor")
if sys.argv[1] == "seed":
    now = datetime.now(timezone.utc)
    pids = []
    for slug in SLUGS:
        pid = f"sp_TEST_it191_{slug}"
        extra = {"pago_ate": now + timedelta(days=20), "plano": "ilim_consumidor"} if slug == "ilimitado-consumidor" else {}
        DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": UID, "slug": slug, "nome": "TEST", "centavos": 0, "forma": "PIX", "status": "pago", "isento": True,
                                       "created_at": now, "paid_at": now, **extra})
        pids.append(pid)
    tok = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}).json()["session_token"]
    from test_iter159_planejamento_portaria_base_legal import DADOS
    r = requests.post(f"{BASE}/motores/isencao-ir-doenca-grave", json={"dados": DADOS["isencao-ir-doenca-grave"]}, headers={"Authorization": f"Bearer {tok}"}).json()
    rv = DB.revisoes_consumidor.insert_one({"user_id": UID, "status": "pronto", "resultado": {"beneficio": "TEST Aposentadoria", "dib": "01/01/2020", "resumo": "TEST resumo revisão 191", "linha_juridica": "TEST",
        "itens": [{"id": "h1", "hipotese": "H1", "rotulo": "Possível", "situacao": "possivel", "motivo": "TEST motivo", "trecho": "", "faltam": []}], "proximos": ["TEST juntar a CTPS"]}}).inserted_id
    cid = "conf_TEST_iter191"
    DB.conferences.insert_one({"conf_id": cid, "user_id": UID, "docs": ["cnis"], "status": "pronto", "created_at": now,
        "result": {"beneficio": "TEST Aposentadoria", "conclusao": "TEST", "itens": [{"requisito": "TEST Tempo especial", "situacao": "Não cumprido", "como_corrigir": "TEST pedir PPP corrigido", "documentos": []}]}})
    import time; time.sleep(2)
    nids = [n["notification_id"] for n in DB.notifications.find({"user_id": UID, "created_at": {"$gte": now}}, {"notification_id": 1})]
    json.dump({"rid": r.get("rid"), "cid": cid, "rv": str(rv), "pids": pids, "nids": nids}, open(ST, "w")); print("seeded", r.get("rid"), len(r.get("roteiro", [])))
else:
    from bson import ObjectId
    s = json.load(open(ST))
    refs = [f"motor:{s['rid']}", f"conf:{s['cid']}", "leitura:revisao", "leitura:pagamentos"]
    print(DB.motor_resultados.delete_one({"rid": s["rid"]}).deleted_count, DB.revisoes_consumidor.delete_one({"_id": ObjectId(s["rv"])}).deleted_count,
          DB.conferences.delete_one({"conf_id": s["cid"]}).deleted_count, DB.servico_pedidos.delete_many({"pedido_id": {"$in": s["pids"]}}).deleted_count,
          DB.passos_feitos.delete_many({"user_id": UID, "ref": {"$in": refs}}).deleted_count,
          DB.notifications.delete_many({"notification_id": {"$in": s["nids"]}}).deleted_count,
          DB.acomp_avisos.delete_many({"user_id": UID, "chave": f"rel:{s['rid']}"}).deleted_count)
