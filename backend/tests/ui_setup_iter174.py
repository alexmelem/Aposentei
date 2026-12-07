"""Iter174 UI: cria dono TEST_ contábil + empresa + funcionário (admissão 2024-03-10) para a tela /folha/[eid]. Uso: python ui_setup_iter174.py criar | apagar <uid> <oid>"""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import iter169_seed as seed  # noqa: E402

HERE = Path(__file__).resolve().parent
if sys.argv[1] == "criar":
    from server import TERMS_VERSION
    o = json.loads(subprocess.check_output([sys.executable, str(HERE / "ui_setup_iter173.py"), "criar"]).decode().strip().splitlines()[-1])
    seed.db.users.update_one({"user_id": o["uid"]}, {"$set": {"perfil_inicial": "contabil", "phone": "11999990000", "private_app_ack_at": datetime.now(timezone.utc),
                                                             "terms_ack_version": TERMS_VERSION}})
    base = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ["EXPO_BACKEND_URL"]).rstrip("/") + "/api"
    h = {"Authorization": f"Bearer {o['tok']}"}
    e = requests.post(f"{base}/folha/empresas", json={"razao": "TEST_ Empresa UI174"}, headers=h, timeout=30).json()
    f = requests.post(f"{base}/folha/empresas/{e['empresa_id']}/funcionarios", json={"nome": "TEST_ Ana UI174", "admissao": "2024-03-10", "salario": 3000}, headers=h, timeout=30).json()
    print(json.dumps({**o, "eid": e["empresa_id"], "fid": f["func_id"]}))
else:
    print(subprocess.check_output([sys.executable, str(HERE / "ui_setup_iter173.py"), "apagar", sys.argv[2], sys.argv[3]]).decode())
