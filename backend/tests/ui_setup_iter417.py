# Iter417 UI seed on top of ui_setup_iter415 (empresa office): produto com preço decimal, OS aberta (func portal) e OS realizada; func com VA decimal. uso: python ui_setup_iter417.py setup|clean
import json, sys
import requests
sys.path.insert(0, '/app/backend/tests')
import test_iter415_presenca_convite as t

c = json.load(open('/tmp/iter415.json'))
E = c["toks"]["empresa"]
H = {"Authorization": f"Bearer {E['token']}", "Content-Type": "application/json", "X-Office-Id": E["office_id"]}
A = t.API

if sys.argv[1] == "setup":
    it = requests.post(f"{A}/office/gestao/estoque", headers=H, json={"nome": "TEST Refri 417", "preco": 12.5, "custo": 7.25, "codigo_barras": "7891000417005"}).json()
    o1 = requests.post(f"{A}/office/os", headers=H, json={"cliente": "TEST Cli Aberta", "descricao": "Instalar tomada", "valor": 150, "func_id": c["fids"]["portal"]}).json()
    o2 = requests.post(f"{A}/office/os", headers=H, json={"cliente": "TEST Cli Feita", "descricao": "Trocar chuveiro", "valor": 220, "func_id": c["fids"]["trab"]}).json()
    t.DB.servico_os.update_one({"os_id": o2["os_id"]}, {"$set": {"status": "realizada", "realizada_em": t.datetime.now(t.timezone.utc), "obs_funcionario": "pronto"}})
    t.DB.folha_funcionarios.update_one({"office_id": E["office_id"], "func_id": c["fids"]["alm"]}, {"$set": {"va": True, "va_modo": "diario", "va_valor": 27.5, "va_desconto_pct": 10}})
    json.dump({"item": it["item_id"], "o1": o1["os_id"], "o2": o2["os_id"]}, open('/tmp/iter417.json', 'w'))
    print(json.load(open('/tmp/iter417.json')))
else:
    oid = E["office_id"]
    for col in ("servico_os", "gestao_lanc", "folha_eventos", "gestao_estoque", "gestao_mov"):
        t.DB[col].delete_many({"office_id": oid})
    t.DB.pdv_seq.delete_one({"_id": f"os:{oid}"})
    print("clean417 ok")
