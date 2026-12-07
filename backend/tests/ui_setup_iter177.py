"""Iter177 UI: empresa com folha 2026-01 fechada + envio registrado (links seed), funcionário afastado hoje. Uso: python ui_setup_iter177.py criar | apagar <uid> <oid>"""
import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import iter169_seed as seed  # noqa: E402

HERE = Path(__file__).resolve().parent
if sys.argv[1] == "criar":
    from server import TERMS_VERSION
    o = json.loads(subprocess.check_output([sys.executable, str(HERE / "ui_setup_iter173.py"), "criar"]).decode().strip().splitlines()[-1])
    now = dt.datetime.now(dt.timezone.utc)
    seed.db.users.update_one({"user_id": o["uid"]}, {"$set": {"perfil_inicial": "contabil", "phone": "11999990000", "private_app_ack_at": now, "terms_ack_version": TERMS_VERSION}})
    seed.db.subscriptions.insert_one({"office_id": o["oid"], "status": "ativa", "ilimitado": True, "plano": "ilim_contador", "periodicidade": "mensal",
                                      "pago_ate": now + dt.timedelta(days=30), "folha": {"ativa": True, "desde": now}})
    base = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ["EXPO_BACKEND_URL"]).rstrip("/") + "/api"
    h = {"Authorization": f"Bearer {o['tok']}"}
    eid = requests.post(f"{base}/folha/empresas", json={"razao": "TEST_ Empresa UI177"}, headers=h, timeout=30).json()["empresa_id"]
    fid = requests.post(f"{base}/folha/empresas/{eid}/funcionarios", json={"nome": "TEST_ Ana UI177", "admissao": "2024-03-10", "salario": 3000}, headers=h, timeout=30).json()["func_id"]
    o.update(eid=eid, fid=fid)
    u = f"{base}/folha/empresas/{eid}/competencias/2026-01"
    requests.put(u, json={"lancamentos": {}}, headers=h, timeout=30)
    requests.post(f"{u}/status", params={"status": "fechada"}, headers=h, timeout=30)
    now = dt.datetime.now(dt.timezone.utc)
    seed.db.folha_competencias.update_one({"office_id": o["oid"], "empresa_id": eid, "competencia": "2026-01"},
                                          {"$set": {"envio": {"em": now, "para": "emp@example.com", "funcionarios": 1, "falhas": 0}}})
    seed.db.folha_links.insert_many([
        {"token": f"TEST_ui177a_{o['oid']}", "office_id": o["oid"], "empresa_id": eid, "competencia": "2026-01", "tipo": "resumo", "destino": "emp@example.com",
         "expira": dt.datetime(2099, 1, 1), "criado_em": now, "aberto_em": now, "aberturas": 2},
        {"token": f"TEST_ui177b_{o['oid']}", "office_id": o["oid"], "empresa_id": eid, "competencia": "2026-01", "tipo": "holerites", "destino": "ana@example.com",
         "destino_nome": "TEST_ Ana UI177", "func_id": fid, "expira": dt.datetime(2099, 1, 1), "criado_em": now}])
    a = requests.post(f"{base}/folha/empresas/{eid}/funcionarios/{fid}/afastamentos", json={"tipo": "incapacidade", "inicio": dt.date.today().isoformat(), "beneficio": "777"},
                      headers=h, timeout=30).json()
    print(json.dumps({**o, "aid": a["afast_id"]}))
else:
    for col in ("folha_empresas", "folha_funcionarios", "folha_competencias", "folha_links", "folha_eventos"):
        seed.db[col].delete_many({"office_id": sys.argv[3]})
    print(subprocess.check_output([sys.executable, str(HERE / "ui_setup_iter173.py"), "apagar", sys.argv[2], sys.argv[3]]).decode())
