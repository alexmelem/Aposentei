# Iter416 UI setup/clean PDV: dono empresa TEST_ + 2 produtos com código de barras + cliente (crediário). uso: setup|clean (dados em /tmp/iter416.json)
import json, sys
import requests
sys.path.insert(0, '/app/backend/tests')
import test_iter415_presenca_convite as t

OUT = '/tmp/iter416.json'


def setup():
    uid, em, h = t.mk_user("pdvui", "empresa")
    oid = t.mk_office(h, "TEST_pdv416 Loja UI", "empresa")
    H = {**h, "X-Office-Id": oid}
    its = {}
    for nome, preco, cod in (("TEST Refrigerante", 7.5, "7891000100103"), ("TEST Biscoito", 4, "7891000200200")):
        r = requests.post(f"{t.API}/office/gestao/estoque", headers=H, json={"nome": nome, "preco": preco, "codigo_barras": cod}, timeout=30)
        assert r.ok, r.text
        its[cod] = r.json()["item_id"]
        requests.post(f"{t.API}/office/gestao/estoque/{its[cod]}/mov", headers=H, json={"tipo": "entrada", "qtd": 50}, timeout=30)
    cli = requests.post(f"{t.API}/office/clients", headers=H, json={"name": "TEST_Cliente Fiado"}, timeout=30).json().get("client_id")
    json.dump({"uid": uid, "email": em, "oid": oid, "token": h["Authorization"][7:], "its": its, "cli": cli}, open(OUT, "w"))
    print(json.dumps({"oid": oid, "its": its, "cli": cli}))


def clean():
    c = json.load(open(OUT))
    o = c["oid"]
    for col in ("gestao_estoque", "gestao_mov", "gestao_lanc", "pdv_caixas", "pdv_vendas", "office_clients"):
        t.DB[col].delete_many({"office_id": o})
    t.DB.gestao_nf_trava.delete_many({"_id": {"$regex": f"^pdv:{o}:"}})
    t.DB.pdv_seq.delete_one({"_id": o})
    t.DB.office_members.delete_many({"office_id": o})
    t.DB.subscriptions.delete_many({"office_id": o, "TEST_i415": True})
    t.DB.offices.delete_one({"office_id": o, "name": {"$regex": "^TEST_"}})
    t.DB.users.delete_one({"user_id": c["uid"]})
    print("clean ok")


if __name__ == "__main__":
    {"setup": setup, "clean": clean}[sys.argv[1]]()
