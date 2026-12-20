# Iter418 UI seed on top of ui_setup_iter415+417: abre o caixa do PDV, entrada de estoque e OS realizada com peças. uso: python ui_setup_iter418.py setup|clean
import json, sys
import requests
sys.path.insert(0, '/app/backend/tests')
import test_iter415_presenca_convite as t

c = json.load(open('/tmp/iter415.json'))
d = json.load(open('/tmp/iter417.json'))
E = c["toks"]["empresa"]
H = {"Authorization": f"Bearer {E['token']}", "Content-Type": "application/json", "X-Office-Id": E["office_id"]}
A = t.API
if sys.argv[1] == "setup":
    requests.post(f"{A}/office/gestao/estoque/{d['item']}/mov", headers=H, json={"tipo": "entrada", "qtd": 10})
    print(requests.post(f"{A}/office/pdv/caixa/abrir", headers=H, json={"abertura": 0}).status_code)
    o3 = requests.post(f"{A}/office/os", headers=H, json={"cliente": "TEST Cli Pecas", "descricao": "Troca de resistência", "valor": 80, "func_id": c["fids"]["trab"], "pecas": [{"item_id": d["item"], "qtd": 2}]}).json()
    t.DB.servico_os.update_one({"os_id": o3["os_id"]}, {"$set": {"status": "realizada", "realizada_em": t.datetime.now(t.timezone.utc)}})
    d["o3"] = o3["os_id"]; json.dump(d, open('/tmp/iter417.json', 'w')); print(d, E["token"][:10], E["office_id"])
else:
    oid = E["office_id"]
    for col in ("pdv_caixas", "pdv_vendas"):
        t.DB[col].delete_many({"office_id": oid})
    t.DB.pdv_seq.delete_one({"_id": oid})
    t.DB.gestao_nf_trava.delete_many({"_id": {"$regex": f"^pdv:{oid}:"}})
    print("clean418 ok")
