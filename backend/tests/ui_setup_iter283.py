"""Iter283 UI: cria 3 espaços TEST_ (empresa, contabil, escritorio) com aceites; grava tokens em /tmp/ui283.json. Use 'apagar' como argumento para limpar."""
import datetime as dt
import json
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
import iter169_seed as seed  # noqa: E402

COLS = ("gestao_lanc", "gestao_notas_rec", "gestao_estoque", "gestao_mov", "office_clients", "nfse_pacote", "nfse_log", "nfse_emitentes", "nfse_notas",
        "office_obrigacoes", "office_crm_contatos", "office_crm_tarefas")
if len(sys.argv) > 1 and sys.argv[1] == "apagar":
    d = json.load(open("/tmp/ui283.json"))
    for x in d.values():
        for c in COLS:
            seed.db[c].delete_many({"office_id": x["oid"]})
        seed.apagar(x["uid"], [x["oid"]])
    print("apagado")
    sys.exit(0)
out = {}
for kind in ("empresa", "contabil", "escritorio"):
    uid, tok = seed.criar_usuario(f"TEST_ UI283 {kind}")
    h = {"Authorization": f"Bearer {tok}"}
    oid = requests.post(f"{API}/offices", json={"name": f"TEST_ UI283 {kind}", "kind": kind}, headers=h).json()["office_id"]
    seed.db.offices.update_one({"office_id": oid}, {"$set": {"crm_teste_ate": dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=3)}})
    print(kind, requests.post(f"{API}/me/private-ack", headers=h).status_code, requests.post(f"{API}/me/consentimento-ia", json={"aceito": True}, headers=h).status_code,
          requests.post(f"{API}/me/perfil-inicial", json={"perfil": kind if kind != "escritorio" else "advogado"}, headers=h).status_code)
    out[kind] = {"uid": uid, "oid": oid, "tok": tok}
json.dump(out, open("/tmp/ui283.json", "w"))
print(json.dumps({k: v["tok"] for k, v in out.items()}))
