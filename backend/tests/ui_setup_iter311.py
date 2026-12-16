"""Iter311 UI setup: períodos e salários do consumidor TEST_ (/tmp/ui302.json). Uso: python ui_setup_iter311.py [longo|curto|limpar]"""
import json
import os
import sys

import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
U = f"{BASE}/api/casos/meu-caso"
s = requests.Session()
s.headers.update({"Authorization": f"Bearer {json.load(open('/tmp/ui302.json'))['token']}"})
modo = sys.argv[1] if len(sys.argv) > 1 else "longo"
if modo == "limpar":
    print(s.put(f"{U}/salarios", json={"itens": [], "regra": "ec103"}, timeout=30).status_code, s.put(f"{U}/periodos", json={"periodos": []}, timeout=30).status_code)
    sys.exit()
fim = "2019-10-31" if modo == "longo" else "2024-06-30"
ini = "1983-01-01" if modo == "longo" else "2024-01-01"
print(s.put(f"{U}/periodos", json={"periodos": [{"pid": "p1", "inicio": ini, "fim": fim, "empresa": "TEST_Alfa"},
                                                {"pid": "p2", "inicio": "2024-03-01", "fim": "2024-03-31", "empresa": "TEST_Beta"}],
                                   "nascimento": "1960-01-01" if modo == "longo" else "1990-01-01", "sexo": "M"}, timeout=30).status_code)
itens = [{"sid": "a1", "competencia": "03/2024", "valor": 5000, "empresa": "TEST_Alfa", "vinculo": "p1"},
         {"sid": "b1", "competencia": "03/2024", "valor": 3500, "empresa": "TEST_Beta", "vinculo": "p2"},
         {"sid": "a2", "competencia": "05/2018", "valor": 2000, "empresa": "TEST_Alfa", "vinculo": "p1"}]
r = s.put(f"{U}/salarios", json={"itens": itens, "regra": "ec103"}, timeout=30)
print(r.status_code, json.dumps(r.json().get("elegibilidade"), ensure_ascii=False))
