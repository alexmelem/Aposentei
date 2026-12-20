# Iter414: setup/clean de dados TEST_ para perfil Empresa (Minha empresa) e Portal do Funcionário com 2 empresas
# uso: python ui_setup_iter414_empresa_portal.py setup|clean   (dados em /tmp/iter414.json)
import json, os, random, sys, uuid
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/')
DB = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
OUT = '/tmp/iter414.json'


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        d = (sum(v * (len(n) + 1 - i) for i, v in enumerate(n)) * 10) % 11
        n.append(d if d < 10 else 0)
    return "".join(map(str, n))


def conta(nome):
    c = cpf()
    em = f"test_i414_{uuid.uuid4().hex[:8]}@exemplo.com"
    r = requests.post(f"{BASE}/api/auth/pin/criar-conta", json={"cpf": c, "nome": nome, "pin": "4141", "email": em, "aceite": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    return {"cpf": c, "email": em, "token": j["session_token"], "user_id": j["user"]["user_id"], "nome": nome}


def H(t):
    return {"Authorization": f"Bearer {t}", "Content-Type": "application/json"}


def setup():
    own = conta("TEST Dono Empresa")
    h = H(own["token"])
    requests.post(f"{BASE}/api/me/private-ack", headers=h, timeout=30)
    requests.post(f"{BASE}/api/me/perfil-inicial", headers=h, json={"perfil": "empresa"}, timeout=30)
    o = requests.post(f"{BASE}/api/offices", headers=h, json={"name": "TEST_Empresa Topo 414", "kind": "empresa"}, timeout=30)
    assert o.status_code in (200, 201), o.text
    mine = requests.get(f"{BASE}/api/offices/mine", headers=h, timeout=30).json()
    oid = [m for m in mine if m.get("kind") == "empresa"][0]["office_id"]
    own["office_id"] = oid
    f2 = conta("TEST Joao Silva")  # 2 empresas
    f1 = conta("TEST Maria Souza")  # 1 empresa
    for f in (f2, f1):
        requests.post(f"{BASE}/api/me/perfil-inicial", headers=H(f["token"]), json={"perfil": "funcionario"}, timeout=30)
    emps, funcs = [], []
    for i, (razao, f) in enumerate([("TEST_Alfa Comercio 414", f2), ("TEST_Beta Servicos 414", f2), ("TEST_Gama Unica 414", f1)]):
        e = f"TEST_e414_{uuid.uuid4().hex[:6]}"
        fid = f"TEST_f414_{uuid.uuid4().hex[:6]}"
        DB.folha_empresas.insert_one({"office_id": oid, "empresa_id": e, "razao": razao, "regime": "simples"})
        c = f["cpf"]
        DB.folha_funcionarios.insert_one({"office_id": oid, "empresa_id": e, "func_id": fid, "nome": f["nome"], "cpf": f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}",
                                          "cargo": f"Cargo {i}", "admissao": "2024-02-01", "salario": 3000, "ativo": True})
        emps.append(e); funcs.append(fid)
    json.dump({"owner": own, "func2": f2, "func1": f1, "empresas": emps, "funcs": funcs}, open(OUT, "w"))
    print(json.dumps({"owner": own["email"], "office": oid, "funcs": funcs}))


def clean():
    c = json.load(open(OUT))
    oid = c["owner"]["office_id"]
    for col in ("folha_empresas", "folha_funcionarios", "portal_pedidos", "folha_competencias"):
        DB[col].delete_many({"office_id": oid, "empresa_id": {"$in": c["empresas"]}})
    uids = [c[k]["user_id"] for k in ("owner", "func2", "func1")] + ([c["ui_user_id"]] if c.get("ui_user_id") else [])  # ui_user_id: conta criada pela tela /(auth)/pin
    DB.office_members.delete_many({"office_id": oid})
    DB.offices.delete_one({"office_id": oid})
    DB.users.delete_many({"user_id": {"$in": uids}})
    print("clean ok")


if __name__ == "__main__":
    {"setup": setup, "clean": clean}[sys.argv[1]]()
