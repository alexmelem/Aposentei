"""Iter307: checks whether the office case's Tempo de contribuição screen starts from the client's CNIS reading in the format the IA prompt returns (dd/mm/aaaa).
Plants 1 TEST_ office_client_cnis for the test client (test_owner_desat office) and deletes it at the end, using the same filter."""
import os

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
OID, CID, CASE = "of_a9afc3c07a08", "oc_04be4bec1fb4", "case_273b615e59d8"
tok = open("/tmp/owner307.txt").read().strip()
H = {"Authorization": f"Bearer {tok}"}
assert db.office_client_cnis.count_documents({"office_id": OID, "client_id": CID}) == 0, "client already has CNIS; abort"
assert db.casos_periodos.count_documents({"caso_id": CASE}) == 0, "case already has periods; abort"
try:
    for fmt, vs in (("dd/mm/aaaa (formato do PROMPT_CNIS)", [{"empregador": "TEST_ Emp BR", "inicio": "01/02/2005", "fim": "30/06/2012"}]),
                    ("ISO", [{"empregador": "TEST_ Emp ISO", "inicio": "2005-02-01", "fim": "2012-06-30", "pagina": 2}])):
        db.office_client_cnis.update_one({"office_id": OID, "client_id": CID}, {"$set": {"office_id": OID, "client_id": CID, "doc_id": "TEST_doc307", "leitura": {"vinculos": vs}}}, upsert=True)
        r = requests.get(f"{BASE}/casos/{CASE}/periodos", headers=H, timeout=30)
        j = r.json()
        print(fmt, r.status_code, "periodos:", [(p["inicio"], p["fim"], p["empresa"], p["documento"], p["pagina"]) for p in j.get("periodos", [])], "originais_ids:", j.get("originais_ids"))
finally:
    print("cleanup cnis:", db.office_client_cnis.delete_one({"office_id": OID, "client_id": CID, "doc_id": "TEST_doc307"}).deleted_count)
