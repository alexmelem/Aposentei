"""UI seed iter399 (conferência NF, painel de vendas, nota fornecedor, portal pedidos). Uso: python ui_seed_iter399.py setup|clean
Requer /tmp/iter336.json (ui_setup_iter336_apoio.py setup). IDs gravados em /tmp/iter399.json."""
import json, os, sys, random
from datetime import datetime, timezone
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/backend/.env')
DB = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
CFG = json.load(open('/tmp/iter336.json'))
OID, APOIO = CFG['owner']['office_id'], CFG['apoio']
MES = datetime.now().strftime("%Y-%m")


def dt(d):
    return datetime.fromisoformat(d + "T15:00:00").replace(tzinfo=timezone.utc)


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        d = (sum(v * (len(n) + 1 - i) for i, v in enumerate(n)) * 10) % 11
        n.append(d if d < 10 else 0)
    return "".join(map(str, n))


def setup():
    ids = {"nf": ["nf_TESTui1", "nf_TESTui2"], "asaas": ["pay_TESTui1", "pay_TESTui2"], "pag": ["TEST_pgui1"], "acbr": ["TESTui3"], "emp": "TEST_empui", "func": "TEST_fui"}
    DB.nfse_notas.insert_many([
        {"office_id": OID, "nf_id": "nf_TESTui1", "referencia": "TEST_refui1", "status": "autorizada", "competencia": MES, "valor": 500.0, "tomador_nome": "TEST_Joao", "descricao": "TEST_Consultoria previdenciária", "numero": "201", "client_id": "oc_TESTui"},
        {"office_id": OID, "nf_id": "nf_TESTui2", "referencia": "TEST_refui2", "status": "autorizada", "competencia": MES, "valor": 320.0, "tomador_nome": "TEST_Zeca", "descricao": "TEST_Parecer", "numero": "202"}])
    DB.acbr_docs.insert_one({"office_id": OID, "id": "TESTui3", "tipo": "nfe", "em": dt(MES + "-03"), "numero": "77", "form": {"produtos": [{"descricao": "TEST_Kit documentos", "quantidade": 3, "valor_unitario": 40}]}})
    DB.baas_transacoes.insert_many([
        {"office_id": OID, "asaas_id": "pay_TESTui1", "tipo": "COBRANCA", "status": "RECEIVED", "valor": 500.0, "contraparte": "TEST_Joao", "client_id": "oc_TESTui", "pago_em": dt(MES + "-02"), "em": dt(MES + "-01"), "descricao": "TEST_honorarios"},
        {"office_id": OID, "asaas_id": "pay_TESTui2", "tipo": "COBRANCA", "status": "RECEIVED", "valor": 320.0, "contraparte": "Beltrano Souza", "pago_em": dt(MES + "-04"), "em": dt(MES + "-02"), "descricao": "TEST_parecer"}])
    DB.forn_pagamentos.insert_one({"office_id": OID, "pag_id": "TEST_pgui1", "forn_id": "fn_TEST", "fornecedor": "TEST_Forn Papelaria", "descricao": "Material", "valor": 150.0,
                                   "vencimento": MES + "-03", "status": "pago", "pago_em": MES + "-03", "avisado": True})
    c = cpf()
    DB.users.update_one({"user_id": APOIO["user_id"]}, {"$set": {"cpf": c}})
    DB.folha_empresas.insert_one({"office_id": OID, "empresa_id": "TEST_empui", "razao": "TEST_Empresa UI", "regime": "simples"})
    DB.folha_funcionarios.insert_one({"office_id": OID, "empresa_id": "TEST_empui", "func_id": "TEST_fui", "nome": "TEST_Bruna Costa", "email": "bruna@exemplo.com", "cpf": c, "admissao": "2024-02-01", "salario": 3000, "ativo": True})
    json.dump(ids, open('/tmp/iter399.json', 'w'))
    print("ok", MES)


def clean():
    DB.nfse_notas.delete_many({"office_id": OID, "nf_id": {"$in": ["nf_TESTui1", "nf_TESTui2"]}})
    DB.acbr_docs.delete_many({"office_id": OID, "id": "TESTui3"})
    DB.baas_transacoes.delete_many({"office_id": OID, "asaas_id": {"$in": ["pay_TESTui1", "pay_TESTui2"]}})
    DB.forn_pagamentos.delete_many({"office_id": OID, "pag_id": "TEST_pgui1"})
    for col in ("folha_empresas", "folha_funcionarios", "portal_pedidos"):
        DB[col].delete_many({"office_id": OID, "empresa_id": "TEST_empui"})
    DB.users.update_one({"user_id": APOIO["user_id"]}, {"$unset": {"cpf": ""}})
    print("clean")


{"setup": setup, "clean": clean}[sys.argv[1]]()
