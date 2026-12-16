"""Iter319: põe o consumidor de /tmp/ui317.json num cenário. Uso: python adhoc_iter319_cenario.py nada|cumpre|restituicao"""
import json
import os
import sys
from datetime import date

import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
U = f"{BASE}/api/casos/meu-caso"
s = requests.Session()
s.headers.update({"Authorization": f"Bearer {json.load(open('/tmp/ui317.json'))['token']}"})
c = sys.argv[1]
if c == "nada":
    per, lotes, nasc = [{"pid": "p1", "inicio": "2015-01-01", "fim": "2026-11-30", "empresa": "TEST_Alfa"}], [("01/2015", "11/2026", 3000, "TEST_Alfa", "p1")], "1990-01-01"
elif c == "restituicao":
    h = date.today()
    ms = [((h.year * 12 + h.month - 1 - k) // 12, (h.year * 12 + h.month - 1 - k) % 12 + 1) for k in (4, 2)]
    per = [{"pid": "p1", "inicio": "2010-01-01", "fim": f"{ms[1][0]}-{ms[1][1]:02d}-28", "empresa": "TEST_Alfa"},
           {"pid": "p2", "inicio": f"{ms[0][0]}-{ms[0][1]:02d}-01", "fim": f"{ms[1][0]}-{ms[1][1]:02d}-28", "empresa": "TEST_Beta"}]
    de, ate = f"{ms[0][1]:02d}/{ms[0][0]}", f"{ms[1][1]:02d}/{ms[1][0]}"
    lotes, nasc = [("01/2012", ate, 7000, "TEST_Alfa", "p1"), (de, ate, 3000, "TEST_Beta", "p2")], "1970-01-01"
else:
    per, lotes, nasc = [{"pid": "p1", "inicio": "1985-01-01", "fim": "2024-12-31", "empresa": "TEST_Alfa"}], [("07/1994", "12/2024", 3000, "TEST_Alfa", "p1")], "1958-03-01"
print(s.put(f"{U}/periodos", json={"sexo": "M", "nascimento": nasc, "periodos": per}, timeout=60).status_code)
print(s.put(f"{U}/salarios", json={"itens": [], "regra": "ec103"}, timeout=60).status_code)
for de, ate, v, e, p in lotes:
    print(s.post(f"{U}/salarios/lote", json={"reajuste_pct": 0, "de": de, "ate": ate, "valor": v, "empresa": e, "vinculo": p}, timeout=60).status_code)
md = s.get(f"{U}/salarios", timeout=60).json()["beneficios"].get("melhor_data")
print("melhor_data:", json.dumps({k: v for k, v in (md or {}).items() if k != "serie"}, ensure_ascii=False)[:400])
