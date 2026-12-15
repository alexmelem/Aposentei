"""Iter286 UI: cria (setup) ou apaga (cleanup) contas TEST_ com espaço empresa e contabil para o Playwright. Uso: python ui_setup_iter284.py setup|cleanup"""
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

OUT = "/tmp/ui286.json"
COLS = ("gestao_extrato", "gestao_lanc", "gestao_notas_rec", "gestao_estoque", "gestao_mov", "office_clients", "office_obrigacoes", "office_crm_contatos", "office_crm_tarefas",
        "office_cases", "office_folha", "office_funcionarios", "nfse_emitentes", "nfse_pacote", "nfse_log", "folha_empresas", "folha_funcionarios", "folha_competencias", "folha_eventos", "folha_links", "gestao_envios", "djen_oabs", "djen_coletas", "djen_publicacoes", "portal_acessos")


def setup():
    out = {}
    for kind in ("escritorio", "empresa", "contabil"):
        uid, tok = seed.criar_usuario(f"TEST_ Iter286 UI {kind}")
        h = {"Authorization": f"Bearer {tok}"}
        r = requests.post(f"{API}/offices", json={"name": f"TEST_ Iter286 {kind}", "kind": kind}, headers=h)
        r.raise_for_status()
        oid = r.json()["office_id"]
        seed.db.offices.update_one({"office_id": oid}, {"$set": {"crm_teste_ate": dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=3)}})
        requests.post(f"{API}/me/private-ack", json={}, headers=h).raise_for_status()  # passa a tela "Antes de começar"
        requests.post(f"{API}/me/perfil-inicial", json={"perfil": kind}, headers=h).raise_for_status()  # passa a escolha de perfil
        requests.post(f"{API}/me/consentimento-ia", json={"aceito": True}, headers=h).raise_for_status()  # passa o aceite de IA
        if kind == "empresa":
            hoje = dt.date.today().isoformat()
            for t, v, d, p in (("receber", 1500, "TEST_ Venda balcão", True), ("pagar", 400, "TEST_ Aluguel", True), ("receber", 300, "TEST_ Cliente X", False), ("pagar", 120, "TEST_ Luz", False)):
                requests.post(f"{API}/office/gestao/lancamentos", json={"tipo": t, "valor": v, "descricao": d, "vencimento": hoje, "pago": p}, headers=h).raise_for_status()
        out[kind] = {"uid": uid, "tok": tok, "oid": oid}
    json.dump(out, open(OUT, "w"))
    print(json.dumps({k: v["oid"] for k, v in out.items()}))


def cleanup():
    out = json.load(open(OUT))
    for x in out.values():
        for c in COLS:
            seed.db[c].delete_many({"office_id": x["oid"]})
        seed.apagar(x["uid"], [x["oid"]])
    print("cleanup ok")


if __name__ == "__main__":
    setup() if sys.argv[1] == "setup" else cleanup()
