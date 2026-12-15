"""Iter296: extra TEST_ data for UI retest (fiscal docs in 2 months for contábil client, long-title cases for empresa) + owner token. Usage: python ui_extra_iter296.py"""
import datetime as dt
import json
import os
import sys
import uuid
from pathlib import Path

import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
import iter169_seed as seed  # noqa: E402

out = json.load(open("/tmp/ui295.json"))
c = out["contabil"]
now = dt.datetime.now(dt.timezone.utc)
prev = (now.replace(day=1) - dt.timedelta(days=5))
docs = [("NFe_TEST_novembro.xml", now), ("DAS_TEST_novembro.pdf", now), ("Recibo_TEST_antigo.pdf", prev)]
for fn, when in docs:
    seed.db.office_client_docs.insert_one({"doc_id": "TEST_" + uuid.uuid4().hex[:10], "office_id": c["oid"], "client_id": c["cid"], "kind": "fiscal",
                                           "filename": fn, "size": 2048, "created_at": when, "deleted_at": None})
e = out["empresa"]
h = {"Authorization": f"Bearer {e['tok']}", "X-Office-Id": e["oid"]}
for t in ("TEST_ Atendimento de Maria Aparecida dos Santos Oliveira Pereira - revisão completa do benefício",
          "TEST_ Caso curto"):
    r = requests.post(f"{API}/office/cases", json={"title": t}, headers=h)
    print("case", r.status_code)
r = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"})
print("owner login", r.status_code)
out["owner"] = {"tok": r.json().get("session_token")}
json.dump(out, open("/tmp/ui295.json", "w"))
print(json.dumps({"contabil_tok": c["tok"][:6], "empresa_tok": e["tok"][:6], "owner": bool(out["owner"]["tok"])}))
