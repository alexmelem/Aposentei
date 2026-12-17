# Iter365 UI setup: caso TEST_ (vínculo 2000-2021 + salários 3000) para testar a invalidez na web; laudo plantado opcional. Modos: setup | laudo | clean
import json
import sys

import requests

sys.path.insert(0, "/app/backend/tests")
from test_iter363_tempo_historico import API, H, OID, PDF, ST as S336, _per, db  # noqa: E402

F = "/tmp/iter365.json"
if sys.argv[1] == "setup":
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_i365ui Inval"}, timeout=30).json()["client_id"]
    cid = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i365ui Invalidez"}, timeout=30).json()["case_id"]
    requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json=_per([
        {"pid": "v1", "inicio": "2000-01-01", "fim": "2021-06-30", "empresa": "TEST Inval Ltda", "tipo": "comum"}]))
    requests.post(f"{API}/casos/{cid}/salarios/lote", headers=H, timeout=60, json={"de": "01/2000", "ate": "06/2021", "valor": 3000})
    st = {"token": S336["owner"]["token"], "cli": cli, "caso": cid, "docs": []}
    json.dump(st, open(F, "w"))
    print(json.dumps(st))
elif sys.argv[1] == "laudo":
    st = json.load(open(F))
    did = requests.post(f"{API}/casos/{st['caso']}/documentos", headers=H, data={"kind": "laudo"}, files={"file": ("TEST_laudo.pdf", PDF, "application/pdf")}, timeout=60).json()["doc_id"]
    db.office_client_docs.update_one({"doc_id": did}, {"$set": {"leitura_tempo": {"deficiencia": False, "incapacidade": {"total_permanente": True, "inicio": "10/09/2021", "ajuda_terceiro": True}}}})
    r = requests.post(f"{API}/casos/{st['caso']}/tempo-docs/{did}/ler", headers=H, timeout=60)
    st["docs"].append(did)
    json.dump(st, open(F, "w"))
    print(r.status_code, r.json().get("mudancas"))
else:
    st = json.load(open(F))
    for d in st["docs"]:
        db.office_client_docs.delete_one({"doc_id": d, "office_id": OID})
    db.casos_periodos.delete_many({"caso_id": st["caso"]})
    db.casos_salarios.delete_many({"caso_id": st["caso"]})
    db.office_cases.delete_one({"case_id": st["caso"], "office_id": OID})
    db.office_clients.delete_one({"client_id": st["cli"], "office_id": OID})
    print("clean ok")
