# Iter420 UI seed: dono empresa TEST_ + produto com estoque + caixa aberto + OS realizada. uso: python ui_setup_iter420.py setup|clean (estado em /tmp/iter420.json)
import json, sys, uuid
from datetime import datetime, timezone
import requests
sys.path.insert(0, '/app/backend/tests')
import test_iter415_presenca_convite as t

A, DB, F = t.API, t.DB, '/tmp/iter420.json'
if sys.argv[1] == "setup":
    uid, em, h = t.mk_user("empresa", "ui420")
    oid = t.mk_office(h, "TEST_i420 Loja UI", "empresa")
    DB.subscriptions.update_one({"office_id": oid, "TEST_i415": True}, {"$set": {"assentos_extra": 5}})
    it = requests.post(f"{A}/office/gestao/estoque", headers=h, json={"nome": "TEST Caneta UI", "preco": 5, "codigo_barras": "7894900011517"}).json()["item_id"]
    requests.post(f"{A}/office/gestao/estoque/{it}/mov", headers=h, json={"tipo": "entrada", "qtd": 30})
    print(requests.post(f"{A}/office/pdv/caixa/abrir", headers=h, json={"abertura": 50}).status_code)
    os_id = f"os_TEST_{uuid.uuid4().hex[:8]}"
    DB.servico_os.insert_one({"office_id": oid, "os_id": os_id, "numero": 1, "descricao": "TEST Troca de tela", "cliente": "TEST Cli UI", "func_nome": "TEST Func", "valor": 60,
                              "status": "realizada", "historico": [], "pecas": [], "criada_em": datetime.now(timezone.utc), "realizada_em": datetime.now(timezone.utc), "criado_em": datetime.now(timezone.utc)})
    json.dump({"uid": uid, "em": em, "oid": oid, "it": it, "os_id": os_id, "token": h["Authorization"][7:]}, open(F, "w"))
    print("setup ok", oid, it, os_id)
else:
    d = json.load(open(F))
    oid = d["oid"]
    for col in ("gestao_estoque", "gestao_mov", "gestao_lanc", "pdv_caixas", "pdv_vendas"):
        DB[col].delete_many({"office_id": oid})
    DB.gestao_nf_trava.delete_many({"_id": {"$regex": f"^pdv:{oid}:"}})
    DB.pdv_seq.delete_one({"_id": oid})
    DB.servico_os.delete_many({"office_id": oid, "os_id": {"$regex": "^os_TEST_"}})
    DB.office_members.delete_many({"office_id": oid})
    DB.subscriptions.delete_many({"office_id": oid, "TEST_i415": True})
    DB.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_"}})
    DB.users.delete_one({"user_id": d["uid"], "email": d["em"]})
    print("clean420 ok")
