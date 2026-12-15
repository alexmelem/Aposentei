"""Iter290 UI: cria/apaga um usuário consumidor TEST_ (sem espaço) para ver a aba Início. Uso: python ui_cliente_iter290.py setup|cleanup"""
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

OUT = "/tmp/ui290_cli.json"
if sys.argv[1] == "setup":
    uid, tok = seed.criar_usuario("TEST_ Iter290 Cliente")
    h = {"Authorization": f"Bearer {tok}"}
    for p, b in (("me/private-ack", {}), ("me/perfil-inicial", {"perfil": "consumidor"}), ("me/consentimento-ia", {"aceito": True})):
        print(p, requests.post(f"{API}/{p}", json=b, headers=h).status_code)
    r = requests.get(f"{API}/servicos/catalogo", headers=h)
    print("catalogo", r.status_code, r.text[:300])
    json.dump({"uid": uid, "tok": tok}, open(OUT, "w"))
else:
    seed.apagar(json.load(open(OUT))["uid"], [])
    print("cleanup ok")
