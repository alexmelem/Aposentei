# Iter415 UI setup/clean: donos empresa/escritorio/contabil (JWT), folha empresa com funcionarios+batidas, conta funcionario (CPF+PIN)
# uso: python ui_setup_iter415.py setup|clean  (dados em /tmp/iter415.json)
import json, os, sys, uuid
from datetime import datetime
import requests
sys.path.insert(0, '/app/backend/tests')
import test_iter415_presenca_convite as t  # helpers mk_user/mk_office/mk_emp/mk_func/bat (reuso)
from ui_setup_iter414_empresa_portal import cpf

OUT = '/tmp/iter415.json'


def setup():
    out = {"users": [], "offices": [], "emps": [], "bats": []}
    toks = {}
    for kind in ("empresa", "escritorio", "contabil"):
        uid, em, h = t.mk_user(kind, kind)
        oid = t.mk_office(h, f"TEST_i415 {kind.title()} UI", kind)
        toks[kind] = {"token": h["Authorization"][7:], "office_id": oid, "user_id": uid}
    oid = toks["empresa"]["office_id"]
    eid = t.mk_emp(oid)
    c = cpf()
    r = requests.post(f"{t.API}/auth/pin/criar-conta", json={"cpf": c, "nome": "TEST Func Portal", "pin": "4151", "email": f"test_i415_{uuid.uuid4().hex[:6]}@exemplo.com", "aceite": True}, timeout=30)
    assert r.status_code == 200, r.text
    fu = r.json()
    requests.post(f"{t.API}/me/perfil-inicial", headers={"Authorization": f"Bearer {fu['session_token']}"}, json={"perfil": "funcionario"}, timeout=30)
    t.S["users"].append(fu["user"]["user_id"])
    fids = {"trab": t.mk_func(oid, eid, "TEST A Trabalhando", t.J_INT), "alm": t.mk_func(oid, eid, "TEST B Almoco", t.J_INT),
            "fal": t.mk_func(oid, eid, "TEST C Faltou", t.J_CEDO),
            "portal": t.mk_func(oid, eid, "TEST Func Portal", t.J_INT, cpf=f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}")}
    for k, n in (("trab", 1), ("alm", 2)):
        for x in ["00:02", "00:05"][:n]:
            t.bat(oid, eid, fids[k], t.HOJE, x)
    json.dump({**t.S, "toks": toks, "eid": eid, "fids": fids, "func": {"cpf": c, "pin": "4151", "token": fu["session_token"], "user_id": fu["user"]["user_id"]}}, open(OUT, "w"), default=str)
    print(json.dumps({"eid": eid, "fids": fids, "offices": t.S["offices"]}))


def clean():
    c = json.load(open(OUT))
    t.DB.ponto_batidas.delete_many({"batida_id": {"$in": c["bats"]}})
    for o, e in c["emps"]:
        t.DB.folha_funcionarios.delete_many({"office_id": o, "empresa_id": e})
        t.DB.folha_empresas.delete_many({"office_id": o, "empresa_id": e})
    for o in c["offices"]:
        t.DB.office_members.delete_many({"office_id": o})
        t.DB.subscriptions.delete_many({"office_id": o, "TEST_i415": True})
        t.DB.offices.delete_one({"office_id": o})
    t.DB.users.delete_many({"user_id": {"$in": c["users"]}})
    print("clean ok")


if __name__ == "__main__":
    {"setup": setup, "clean": clean}[sys.argv[1]]()
