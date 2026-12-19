"""Seed de UI para ponto/PPP/RPA: usa o escritório TEST do iter336 (rode `ui_setup_iter336_apoio.py setup` antes).
Cria empresa da folha TEST_ponto e liga a funcionária ao cliente teste@inssfacil.com (CPF 998.569.829-01) para a Área do Funcionário.
Uso: python tests/ui_seed_ponto.py setup | clean"""
import json, os, sys
from datetime import datetime, timezone
from pymongo import MongoClient
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
EID, FID = "TEST_ponto_emp", "TEST_ponto_f1"


def setup():
    oid = json.load(open("/tmp/iter336.json"))["owner"]["office_id"]
    u = db.users.find_one({"email": "teste@inssfacil.com"}, {"user_id": 1})
    db.subscriptions.update_one({"office_id": oid}, {"$set": {"office_id": oid, "ilimitado": True, "status": "ativa", "folha": True}}, upsert=True)
    db.folha_empresas.update_one({"empresa_id": EID}, {"$set": {"office_id": oid, "empresa_id": EID, "razao": "TEST_Empresa Ponto Ltda", "cnpj": "11.222.333/0001-81", "regime": "simples", "rat_pct": 2}}, upsert=True)
    db.folha_funcionarios.update_one({"func_id": FID}, {"$set": {"office_id": oid, "empresa_id": EID, "func_id": FID, "nome": "Maria Teste", "cpf": "99856982901", "cargo": "Auxiliar",
                                                                "admissao": "2025-03-01", "salario": 2500, "dependentes": 0, "ativo": True, "portal_user_id": u["user_id"],
                                                                "portal_em": datetime.now(timezone.utc)}}, upsert=True)
    print(json.dumps({"office_id": oid, "empresa_id": EID, "func_id": FID, "rota_empresa": f"/folha/{EID}"}))


def clean():
    for c in ("folha_funcionarios", "folha_empresas", "ponto_batidas", "ponto_ajustes", "rpas", "folha_competencias", "folha_eventos"):
        db[c].delete_many({"empresa_id": EID})
    if os.path.exists("/tmp/iter336.json"):  # só o escritório TEST_i336
        db.gestao_lanc.delete_many({"office_id": json.load(open("/tmp/iter336.json"))["owner"]["office_id"], "origem": "rpa"})
    print("cleaned")


{"setup": setup, "clean": clean}[sys.argv[1]]()
