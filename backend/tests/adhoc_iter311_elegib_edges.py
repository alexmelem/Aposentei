"""Iter311 adhoc: bordas da elegibilidade (modo direto, mulher 30 anos, rural, PcD). Consumidor TEST_ de /tmp/ui302.json; limpa no fim."""
import json
import os

import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
U = f"{BASE}/api/casos/meu-caso"
s = requests.Session()
s.headers.update({"Authorization": f"Bearer {json.load(open('/tmp/ui302.json'))['token']}"})


def el(body):
    r = s.put(f"{U}/periodos", json=body, timeout=30)
    print(" put", r.status_code, r.text[:150] if r.status_code != 200 else "")
    return s.get(f"{U}/salarios", timeout=30).json()["elegibilidade"]


print("direto 40 anos M 1955:", el({"modo": "direto", "tempo_direto_dias": 40 * 366, "nascimento": "1955-01-01", "sexo": "M"}))
print("F 31 anos ate 2019:", el({"periodos": [{"pid": "p1", "inicio": "1988-01-01", "fim": "2019-06-30", "empresa": "TEST_F"}], "nascimento": "1968-01-01", "sexo": "F"}))
print("rural 16 anos, M 1960:", el({"periodos": [{"pid": "p1", "inicio": "2008-01-01", "fim": "2024-06-30", "empresa": "TEST_R", "tipo": "rural"}], "nascimento": "1960-01-01", "sexo": "M"}))
print("pcd grave 26 anos:", el({"periodos": [{"pid": "p1", "inicio": "1998-01-01", "fim": "2024-06-30", "empresa": "TEST_P", "deficiencia": "grave"}], "nascimento": "1975-01-01", "sexo": "M", "deficiencia_alvo": "grave"}))
print("especial 25 anos 1990-2015 nasc 1970:", el({"periodos": [{"pid": "p1", "inicio": "1990-01-01", "fim": "2015-01-31", "empresa": "TEST_E", "tipo": "especial", "grau": "25"}], "nascimento": "1970-01-01", "sexo": "M"}))
s.put(f"{U}/periodos", json={"periodos": []}, timeout=30)
s.put(f"{U}/salarios", json={"itens": [], "regra": "ec103"}, timeout=30)
