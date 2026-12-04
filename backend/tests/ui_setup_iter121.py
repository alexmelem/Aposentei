"""UI setup/cleanup iter121: cliente TEST com caso compartilhado (relatório) e minuta inserida; escritório de teste resgata. `cleanup` apaga por id."""
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

HERE = os.path.dirname(__file__)
load_dotenv(os.path.join(HERE, "..", ".env"))
load_dotenv(os.path.join(HERE, "..", "..", "frontend", ".env"))
B = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/iter121_ui.json"

if sys.argv[1:] == ["cleanup"]:
    st = json.load(open(F))
    for p in DB.pecas.find({"$or": [{"peca_id": st["peca_id"]}, {"base_peca_id": st["peca_id"]}], "user_id": st["user_id"]}, {"peca_id": 1}):
        DB.pecas.delete_one({"peca_id": p["peca_id"]})
    DB.transferencias.delete_one({"transf_id": st["transf_id"]})
    for c in ("notifications", "user_sessions", "prazos"):
        DB[c].delete_many({"user_id": st["user_id"]})
    DB.users.delete_one({"user_id": st["user_id"]})
    for pid in json.load(open("/tmp/iter121_admin_pecas.json")) if os.path.exists("/tmp/iter121_admin_pecas.json") else []:
        DB.pecas.delete_one({"peca_id": pid})
    if st.get("admin_prazo_novo"):
        DB.prazos.delete_one({"user_id": st["admin_uid"], "tipo": "recurso"})
    print("cleaned")
    sys.exit(0)

run = uuid.uuid4().hex[:6]
d = requests.post(f"{B}/auth/signup", json={"email": f"test_iter121_ui_{run}@example.com", "password": "Teste123!", "name": "TEST_It121 Cliente UI", "phone": "11987654321", "accept_terms": True}).json()
uid, h = d["user"]["user_id"], {"Authorization": f"Bearer {d['session_token']}"}
t = requests.post(f"{B}/app/casos/meu/transferencia", json={"itens": ["relatorio"], "consentimento": True}, headers=h).json()
o = requests.post(f"{B}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}).json()
r = requests.post(f"{B}/office/transferencias/resgatar", json={"codigo": t["codigo"]}, headers={"Authorization": f"Bearer {o['session_token']}"})
assert r.status_code == 200, r.text
pid = f"pc_TEST_ui_{run}"
DB.pecas.insert_one({"peca_id": pid, "user_id": uid, "office_id": None, "slug": "recurso-negativa", "tipo": "recurso_guiado", "versao": 1, "titulo": "TEST_ Recurso guiado UI",
                     "secoes": [{"titulo": "Fatos", "paragrafos": ["Texto original do cliente."]}, {"titulo": "Pedido", "paragrafos": ["Peço a revisão."]}],
                     "pendencias": ["Juntar CTPS"], "aviso": "x", "especie_chave": "nao_informada", "base_peca_id": None, "created_at": datetime.now(timezone.utc)})
adm = DB.users.find_one({"email": "equipe@inssfacil.com"}, {"user_id": 1})["user_id"]
st = {"user_id": uid, "transf_id": t["transf_id"], "peca_id": pid, "admin_uid": adm, "admin_prazo_novo": not DB.prazos.find_one({"user_id": adm, "tipo": "recurso"})}
json.dump(st, open(F, "w"))
print(st, DB.servico_pedidos.count_documents({"user_id": adm, "slug": "recurso-negativa", "status": "pago"}))
