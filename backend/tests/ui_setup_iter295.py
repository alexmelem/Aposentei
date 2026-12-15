"""Iter295 UI (barra inferior + cabeçalho azul): cria (setup) ou apaga (cleanup) contas TEST_ contabil/empresa com 1 cliente TEST_. Uso: python ui_setup_iter295.py setup|cleanup"""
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

OUT = "/tmp/ui295.json"
COLS = ("gestao_extrato", "gestao_lanc", "gestao_notas_rec", "gestao_estoque", "gestao_mov", "office_clients", "office_obrigacoes", "office_crm_contatos", "office_crm_tarefas",
        "office_cases", "office_folha", "office_funcionarios", "nfse_emitentes", "nfse_pacote", "nfse_log", "folha_empresas", "folha_funcionarios", "folha_competencias", "folha_eventos",
        "folha_links", "gestao_envios", "portal_acessos", "pasta_links")


def setup():
    out = {}
    for kind in ("contabil", "empresa"):
        uid, tok = seed.criar_usuario(f"TEST_ Iter295 UI {kind}")
        h = {"Authorization": f"Bearer {tok}"}
        r = requests.post(f"{API}/offices", json={"name": f"TEST_ Iter295 {kind}", "kind": kind}, headers=h)
        r.raise_for_status()
        oid = r.json()["office_id"]
        seed.db.offices.update_one({"office_id": oid}, {"$set": {"crm_teste_ate": dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=3)}})
        requests.post(f"{API}/me/private-ack", json={}, headers=h).raise_for_status()
        requests.post(f"{API}/me/perfil-inicial", json={"perfil": kind}, headers=h).raise_for_status()
        requests.post(f"{API}/me/consentimento-ia", json={"aceito": True}, headers=h).raise_for_status()
        c = requests.post(f"{API}/office/clients", json={"name": "TEST_ Cliente Pasta", "contact": "11999990000"}, headers={**h, "X-Office-Id": oid})
        c.raise_for_status()
        out[kind] = {"uid": uid, "tok": tok, "oid": oid, "cid": c.json().get("client_id")}
    json.dump(out, open(OUT, "w"))
    print(json.dumps({k: {"oid": v["oid"], "cid": v["cid"]} for k, v in out.items()}))


def cleanup():
    out = json.load(open(OUT))
    for x in out.values():
        if "oid" not in x:
            continue  # entrada auxiliar (token do dono), não é conta TEST_
        seed.db.office_client_docs.delete_many({"office_id": x["oid"]})
        for c in COLS:
            seed.db[c].delete_many({"office_id": x["oid"]})
        seed.apagar(x["uid"], [x["oid"]])
    print("cleanup ok")


if __name__ == "__main__":
    setup() if sys.argv[1] == "setup" else cleanup()
