# setup TEST contabil space for MotorServico prefill check; python contabil_setup.py [cleanup]
import json, os, sys, uuid, requests
from datetime import datetime, timezone
from dotenv import load_dotenv
from pymongo import MongoClient
sys.path.insert(0, "/app/backend/tests")
load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
B = os.environ["EXPO_PUBLIC_BACKEND_URL"]
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
if len(sys.argv) > 1:
    st = json.load(open("/tmp/iter223_contabil.json"))
    oid = st["oid"]
    for c in ("office_clients", "office_members", "acesso_espaco_log", "read_log", "subscriptions", "office_client_cnis", "office_client_docs"):
        DB[c].delete_many({"office_id": oid})
    DB.offices.delete_one({"office_id": oid})
    u = DB.users.find_one({"email": st["email"]})
    if u:
        DB.acesso_espaco_log.delete_many({"user_id": u["user_id"]}); DB.registros_declarados.delete_many({"user_id": u["user_id"]}); DB.users.delete_one({"_id": u["_id"]})
    print("cleaned"); sys.exit()
import conftest  # noqa: shim de signup
from test_iter222_ficha_cliente import LEIT
email = f"test_cont223_{uuid.uuid4().hex[:8]}@example.org"
r = requests.post(f"{B}/api/auth/signup", json={"email": email, "password": "Senha12345!", "name": "TEST Cont223", "phone": "11987654321", "accept_terms": True})
tok = r.json()["session_token"]; h = {"Authorization": f"Bearer {tok}"}
e = requests.post(f"{B}/api/espacos", json={"catalogo": "contabil", "nome": "TEST Cont223 Esc"}, headers=h); print("espaco", e.status_code, e.text[:200])
oid = e.json()["office_id"]
json.dump({"oid": oid, "email": email, "tok": tok}, open("/tmp/iter223_contabil.json", "w"))
c = requests.post(f"{B}/api/office/clients", json={"name": "TEST_Func Cont223", "contact": "x", "situation": "novo"}, headers=h); print("cli", c.status_code, c.text[:200])
if c.status_code == 200:
    cid = c.json()["client_id"]
    cl = DB.office_clients.find_one({"client_id": cid}, {"_id": 0})
    rep = {k: cl[k] for k in ("office_id",) if k in cl}
    DB.office_client_cnis.insert_one({**rep, "client_id": cid, "doc_id": "TEST_doc", "leitura": LEIT, "regularizados": [], "lido_em": datetime.now(timezone.utc)})
    st = json.load(open("/tmp/iter223_contabil.json")); st["cid"] = cid; json.dump(st, open("/tmp/iter223_contabil.json", "w"))
    print("calc", requests.get(f"{B}/api/office/clients/{cid}/calculo-dados", headers=h).json())
sv = requests.get(f"{B}/api/espaco/servicos", headers=h).json()
print([(x["slug"], x.get("pode")) for x in sv.get("servicos", []) if "simul" in x["slug"] or "requer" in x["slug"]])
p = requests.get(f"{B}/api/espaco/servico/requerimento-beneficio-trabalhador/pagina", headers=h).json(); print("pagina", p.get("motor"), p.get("trava"))
print(open("/tmp/iter223_contabil.json").read())
