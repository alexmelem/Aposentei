# iter446: limpeza dos registros criados nos testes de UI (só pelos ids)
import os
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/backend/.env')
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
for iid in ["it_17aa1ecccd", "it_ef58fc94bf"]:
    print(iid, db.gestao_estoque.delete_one({"item_id": iid, "office_id": "of_demo_empresa", "nome": {"$regex": "^TEST_"}}).deleted_count)
    db.gestao_mov.delete_many({"item_id": iid, "office_id": "of_demo_empresa"})
print("folha", db.folha_empresas.delete_one({"empresa_id": "fe_acc3f0602f", "razao": {"$regex": "^TEST_"}}).deleted_count)
print("restantes TEST_ no estoque demo:", [(i["item_id"], i["nome"]) for i in db.gestao_estoque.find({"office_id": "of_demo_empresa", "nome": {"$regex": "^TEST_"}, "removido_em": None}, {"_id": 0, "item_id": 1, "nome": 1})])
u = db.users.find_one({"email": "revisao@aposentei.com"}, {"_id": 0, "perfil_inicial": 1})
print("demo perfil_inicial", u)
