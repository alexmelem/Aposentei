"""Iter281 UI: depois de iter279_ui_seed.py criar, faz os aceites e mostra o painel da carteira do escritório contábil de teste."""
import json
import os

import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
d = json.load(open("/tmp/ui279.json"))
h = {"Authorization": f"Bearer {d['cont']['tok']}"}
print(requests.post(f"{API}/me/private-ack", headers=h).status_code, requests.post(f"{API}/me/consentimento-ia", json={"aceito": True}, headers=h).status_code,
      requests.post(f"{API}/me/perfil-inicial", json={"perfil": "contabil"}, headers=h).status_code)
j = requests.get(f"{API}/office/crm/obrigacoes", headers=h).json()
print(j["mes"], {k: j["carteira"][k] for k in ("em_dia", "pendencia", "atraso")}, [(k["nome"], k["status"], k["abertas"], k["atrasadas"]) for k in j["carteira"]["clientes"]])
print([(o["cliente_nome"], o["chave"], o["status"], o["guia_wa"]) for o in j["obrigacoes"] if o["guia_wa"]])
print(requests.get(f"{API}/office/crm/automacoes", headers=h).json())
