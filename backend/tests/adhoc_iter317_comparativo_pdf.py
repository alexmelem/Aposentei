"""Iter317 adhoc: imprime comparativo/outros do cenário homem 1958 e procura termos no PDF (whitespace normalizado)."""
import io
import json
import os
import re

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
s.post(f"{U}/salarios/lote", json={"de": "07/1994", "ate": "12/2024", "valor": 3000, "empresa": "TEST_Alfa", "vinculo": "p1", "reajuste_pct": 0}, timeout=60)
j = s.put(f"{U}/salarios/dib", json={"dib": "", "dependentes": 3}, timeout=60).json()
b = j["beneficios"]
print("piso", b["piso"], "teto", b["teto"], "melhor", b["melhor"], "ref", b["referencia"])
for x in b["itens"]:
    print(("★" if x["melhor"] else " "), x["cumpre"], x["regra"], x["valor"], x["coeficiente"], "T" if x.get("transicao") else "", "A" if x.get("adquirido") else "", "|", x["fundamento"][-90:], "|", x["falta"])
for x in b["outros"]:
    print(x["cumpre"], x["beneficio"], x["valor"], "|", x["fundamento"][:80])
link = s.post(f"{U}/salarios/relatorio-link", timeout=60).json()["url"]
pdf = s.get(link if link.startswith("http") else f"{BASE}{link}", timeout=60)
txt = re.sub(r"\s+", " ", " ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf.content)).pages))
for t in ("Regra dos pontos", "Idade mínima progressiva", "Pedágio de 100%", "Pedágio de 50%", "Fator previdenciário", "transição", "Pensão por morte", "Auxílio-acidente", "incapacidade temporária", "3 dependentes", "MELHOR"):
    i = txt.find(t)
    print(t, "->", i, txt[i:i + 120] if i >= 0 else "")
