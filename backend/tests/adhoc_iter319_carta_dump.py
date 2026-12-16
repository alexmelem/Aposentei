"""Iter319: imprime o texto da carta ao cliente do consumidor de /tmp/ui317.json (cenário que já cumpre)."""
import io
import json
import os

import requests
from dotenv import load_dotenv
from pypdf import PdfReader

load_dotenv('/app/frontend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
U = f"{BASE}/api/casos/meu-caso"
s = requests.Session()
s.headers.update({"Authorization": f"Bearer {json.load(open('/tmp/ui317.json'))['token']}"})
s.put(f"{U}/periodos", json={"sexo": "M", "nascimento": "1958-03-01", "periodos": [{"pid": "p1", "inicio": "1985-01-01", "fim": "2024-12-31", "empresa": "TEST_Alfa"}]}, timeout=60)
s.put(f"{U}/salarios", json={"itens": [], "regra": "ec103"}, timeout=60)
s.post(f"{U}/salarios/lote", json={"reajuste_pct": 0, "de": "07/1994", "ate": "12/2024", "valor": 3000, "empresa": "TEST_Alfa", "vinculo": "p1"}, timeout=60)
j = s.get(f"{U}/salarios", timeout=60).json()
md = j["beneficios"]["melhor_data"]
print("MELHOR_DATA", json.dumps({k: v for k, v in md.items() if k != "serie"}, ensure_ascii=False))
print("SERIE", [(x["mes"], x["valor"]) for x in md["serie"]])
print("CUMPRE", [(x["regra"], x["valor"]) for x in j["beneficios"]["itens"] if x["cumpre"]])
u = s.post(f"{U}/salarios/carta-link", timeout=60).json()["url"]
p = requests.get(f"{BASE}{u}", timeout=60)
open("/tmp/carta319.pdf", "wb").write(p.content)
for pg in PdfReader(io.BytesIO(p.content)).pages:
    print("----PAGE----")
    print(pg.extract_text())
