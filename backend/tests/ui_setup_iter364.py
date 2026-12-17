# Iter364 UI setup: caso TEST_ com vínculo + PPP + laudo aplicados (leituras plantadas) para o cliente de /tmp/iter364.json; modos: setup | clean
import json
import sys

import requests

sys.path.insert(0, "/app/backend/tests")
from test_iter363_tempo_historico import API, H, OID, _per, db  # noqa: E402

ST = json.load(open("/tmp/iter364.json"))
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"

if sys.argv[1] == "setup":
    cli = ST["cli"]
    cid = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i364 Caso UI"}, timeout=30).json()["case_id"]
    requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json=_per([
        {"pid": "e1", "inicio": "2000-01-01", "fim": "2010-12-31", "empresa": "TEST Metalurgica Zeta Industria e Comercio Ltda", "tipo": "comum"}]))
    docs = []
    for kind, lt in (("ppp", {"empregador": "TEST Metal Z", "periodos": [{"inicio": "01/01/2003", "fim": "31/12/2005", "especial": True, "grau": "25"}]}),
                     ("laudo", {"deficiencia": True, "grau": "leve", "inicio": "01/01/2001"})):
        did = requests.post(f"{API}/casos/{cid}/documentos", headers=H, data={"kind": kind}, files={"file": (f"TEST_{kind}.pdf", PDF, "application/pdf")}, timeout=60).json()["doc_id"]
        db.office_client_docs.update_one({"doc_id": did}, {"$set": {"leitura_tempo": lt}})
        requests.post(f"{API}/casos/{cid}/tempo-docs/{did}/ler", headers=H, timeout=60)
        docs.append(did)
    ST.update({"caso": cid, "docs": docs})
    json.dump(ST, open("/tmp/iter364.json", "w"))
    print(json.dumps(ST))
else:
    for d in ST.get("docs", []):
        db.office_client_docs.delete_one({"doc_id": d, "office_id": OID})
    if ST.get("caso"):
        db.casos_periodos.delete_many({"caso_id": ST["caso"]})
        db.office_cases.delete_one({"case_id": ST["caso"], "office_id": OID})
    print("clean ok")
