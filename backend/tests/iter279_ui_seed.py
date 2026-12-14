"""Iter279 UI: cria (python iter279_ui_seed.py criar) ou apaga (apagar) os escritórios TEST_ contábil/advocacia para o Playwright; ids em /tmp/ui279.json."""
import datetime as dt
import json
import sys

import requests

import iter169_seed as seed
from test_iter279_crm_contabil import API, _office, _cleanup

if sys.argv[1] == "criar":
    uid, h, oid = _office("contabil")
    cids = {}
    for nome, area, etapa, email in (("TEST_ Padaria UI", "Simples Nacional", "analise", "teste279ui@exemplo.com"), ("TEST_ Presumido UI", "Lucro Presumido", "ativo", "")):
        cids[nome] = requests.post(f"{API}/office/crm/clientes", json={"name": nome, "etapa": etapa, "area": area, "email": email}, headers=h).json()["client_id"]
    requests.patch(f"{API}/office/crm/clientes/{cids['TEST_ Padaria UI']}", json={"tem_funcionarios": True, "porte": "ME"}, headers=h)
    uid2, h2, oid2 = _office("escritorio")
    json.dump({"cont": {"uid": uid, "oid": oid, "tok": h["Authorization"][7:], "cids": cids}, "esc": {"uid": uid2, "oid": oid2, "tok": h2["Authorization"][7:]}}, open("/tmp/ui279.json", "w"))
    print(open("/tmp/ui279.json").read())
else:
    d = json.load(open("/tmp/ui279.json"))
    _cleanup(d["cont"]["uid"], d["cont"]["oid"])
    _cleanup(d["esc"]["uid"], d["esc"]["oid"])
    print("apagado")
