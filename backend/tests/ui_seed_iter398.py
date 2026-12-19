"""UI seed iter398 (owner office from /tmp/iter336.json): TEST_ client + whatsapp doc, TEST_ forn pagamento, portal folha for apoio. Usage: seed|clean"""
import json, os, random, sys
from datetime import datetime, timezone
import requests
from dotenv import load_dotenv
from pymongo import MongoClient
sys.path.insert(0, '/app/backend')
load_dotenv('/app/frontend/.env'); load_dotenv('/app/backend/.env')
B = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/')
DB = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
C = json.load(open('/tmp/iter336.json'))
OID = C['owner']['office_id']
H = {"Authorization": f"Bearer {C['owner']['token']}"}


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        d = (sum(v * (len(n) + 1 - i) for i, v in enumerate(n)) * 10) % 11
        n.append(d if d < 10 else 0)
    return "".join(map(str, n))


if sys.argv[1] == "seed":
    import folha as _fp
    cid = requests.post(f"{B}/api/office/clients", headers=H, json={"name": "TEST_Cliente WA UI", "contact": "11988887777"}).json()["client_id"]
    DB.office_client_docs.insert_one({"office_id": OID, "client_id": cid, "doc_id": "ocd_TESTui398", "filename": "TEST_comprovante.jpg", "storage_path": "x",
                                      "content_type": "image/jpeg", "size": 10, "origem": "whatsapp", "kind": "whatsapp", "created_at": datetime.now(timezone.utc), "deleted_at": None})
    DB.forn_pagamentos.insert_one({"office_id": OID, "pag_id": "TEST_pg_ui398", "forn_id": "fn_TEST", "fornecedor": "TEST_Fornecedor UI", "descricao": "Aluguel",
                                   "valor": 250.0, "vencimento": datetime.now().strftime("%Y-%m-15"), "status": "pendente", "recorrente": False, "avisado": True})
    c = cpf()
    DB.users.update_one({"user_id": C['apoio']['user_id']}, {"$set": {"cpf": c}})
    f = {"office_id": OID, "empresa_id": "TEST_emp_ui398", "func_id": "TEST_f_ui398", "nome": "TEST_Ana", "cpf": c, "admissao": "2024-02-01", "salario": 3000, "ativo": True, "cargo": "Assistente"}
    DB.folha_empresas.insert_one({"office_id": OID, "empresa_id": "TEST_emp_ui398", "razao": "TEST_Empresa UI", "regime": "simples", "pagamento_auto": {"ativo": True, "dia": 5}})
    DB.folha_funcionarios.insert_one(dict(f))
    DB.folha_competencias.insert_one({"office_id": OID, "empresa_id": "TEST_emp_ui398", "competencia": "2026-11", "status": "fechada",
                                      "resultado": _fp.calcular_folha({"razao": "TEST_Empresa UI", "regime": "simples"}, [f], {}, "2026-11")})
    json.dump({"cid": cid}, open('/tmp/iter398.json', 'w'))
    print("seeded", cid)
else:
    s = json.load(open('/tmp/iter398.json'))
    DB.office_client_docs.delete_one({"doc_id": "ocd_TESTui398"})
    DB.office_clients.delete_one({"office_id": OID, "client_id": s["cid"]})
    DB.forn_pagamentos.delete_one({"pag_id": "TEST_pg_ui398"})
    DB.users.update_one({"user_id": C['apoio']['user_id']}, {"$unset": {"cpf": ""}})
    for col in ("folha_empresas", "folha_funcionarios", "folha_competencias"):
        DB[col].delete_many({"office_id": OID, "empresa_id": "TEST_emp_ui398"})
    DB.offices.update_one({"office_id": OID}, {"$pull": {"funcoes_custom": {"nome": {"$regex": "^TEST_"}}}})
    print("cleaned")
