# Iter417 adhoc: concorrência (duplo toque) em OS liberar e PLR confirmar. Usa office TEST do ui_setup_iter415; limpa só o que cria.
import json, sys, threading
import requests
sys.path.insert(0, '/app/backend/tests')
import test_iter415_presenca_convite as t

c = json.load(open('/tmp/iter415.json')); E = c["toks"]["empresa"]; oid = E["office_id"]
H = {"Authorization": f"Bearer {E['token']}", "Content-Type": "application/json", "X-Office-Id": oid}
A = t.API


def par(fn, n=4):
    out = []
    th = [threading.Thread(target=lambda: out.append(fn())) for _ in range(n)]
    [x.start() for x in th]; [x.join() for x in th]
    return out


o = requests.post(f"{A}/office/os", headers=H, json={"cliente": "TEST Race", "descricao": "Race", "valor": 99, "func_id": c["fids"]["trab"]}).json()
t.DB.servico_os.update_one({"os_id": o["os_id"]}, {"$set": {"status": "realizada", "realizada_em": t.datetime.now(t.timezone.utc)}})
res = par(lambda: requests.patch(f"{A}/office/os/{o['os_id']}", headers=H, json={"acao": "liberar"}).status_code)
n = t.DB.gestao_lanc.count_documents({"office_id": oid, "descricao": {"$regex": f"^OS nº {o['numero']} "}})
print("OS liberar x4 status:", res, "lancamentos a receber criados:", n)

res = par(lambda: requests.post(f"{A}/folha/empresas/{c['eid']}/plr", headers=H, json={"modo": "igual", "valor": 10, "data_pagamento": "2027-06-10", "confirmar": True}).status_code)
n2 = t.DB.folha_eventos.count_documents({"office_id": oid, "tipo": "plr", "ref": "2027-06-10"})
print("PLR confirmar x4 status:", res, "eventos plr na data:", n2)
t.DB.folha_eventos.delete_many({"office_id": oid, "tipo": "plr", "ref": "2027-06-10"})
