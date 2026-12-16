"""Iter317: fator previdenciário com tábua IBGE, regras de transição/direito adquirido no comparativo e outros benefícios (sal-outros), via URL pública.
Pré: python tests/ui_setup_iter317.py (consumidor TEST_ novo). Rode com -n 0, na ordem. Depois: python tests/ui_setup_iter317.py limpar"""
import io
import json
import os
from datetime import date

import pytest
import requests
from dotenv import load_dotenv

import simulacao as SIM

load_dotenv('/app/frontend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
U = f"{BASE}/api/casos/meu-caso"


@pytest.fixture(scope="module")
def s():
    if not os.path.exists("/tmp/ui317.json"):
        pytest.skip("rode ui_setup_iter317.py")
    x = requests.Session()
    x.headers.update({"Authorization": f"Bearer {json.load(open('/tmp/ui317.json'))['token']}"})
    return x


def _cenario(s, nasc, ini, fim, de, ate, valor=3000):
    assert s.put(f"{U}/periodos", json={"sexo": "M", "nascimento": nasc, "periodos": [{"pid": "p1", "inicio": ini, "fim": fim, "empresa": "TEST_Alfa"}]}, timeout=60).status_code == 200
    assert s.put(f"{U}/salarios", json={"itens": [], "regra": "ec103"}, timeout=60).status_code == 200
    r = s.post(f"{U}/salarios/lote", json={"de": de, "ate": ate, "valor": valor, "empresa": "TEST_Alfa", "vinculo": "p1", "reajuste_pct": 0}, timeout=60)
    assert r.status_code == 200, r.text
    assert s.put(f"{U}/salarios/dib", json={"dib": "", "dependentes": 1}, timeout=60).status_code == 200
    return s.get(f"{U}/salarios", timeout=60).json()


# Fator: tábua vigente muda em 1º/12 (2024 até 30/11/2026; 2025 a partir de 01/12/2026)
def test_fator_tabua():
    assert SIM.tabua_vigente(date(2026, 1, 1)) == (2024, True)
    assert SIM.tabua_vigente(date(2026, 12, 16)) == (2025, True)
    f24 = SIM.fator_previdenciario(720, 420, False, em=date(2026, 1, 1))
    assert abs(f24 - 0.8202) < 0.001
    assert SIM.fator_previdenciario(720, 420, False, em=date(2026, 12, 16)) != f24


# Homem 01/03/1958, 1985-2024: pontos, idade progressiva, pedágios 100% e 50% (com fator) e uma única melhor
def test_transicoes_homem_1958(s):
    j = _cenario(s, "1958-03-01", "1985-01-01", "2024-12-31", "07/1994", "12/2024")
    it = j["beneficios"]["itens"]
    nomes = {x["regra"]: x for x in it}
    for n in ("Regra dos pontos", "Idade mínima progressiva", "Pedágio de 100%", "Pedágio de 50%"):
        assert n in nomes and nomes[n]["cumpre"] and nomes[n]["transicao"], (n, list(nomes))
    p50 = nomes["Pedágio de 50%"]
    assert "Fator previdenciário" in p50["fundamento"] and "tábua IBGE" in p50["fundamento"]
    assert abs(p50["coeficiente"] - 100 * float(p50["fundamento"].split("Fator previdenciário ")[-1].split(" ")[0].replace(",", "."))) < 0.1  # fator pode passar de 1
    assert sum(1 for x in it if x["melhor"]) == 1 and j["beneficios"]["melhor"]
    assert not any(x.get("adquirido") for x in it)  # 34a10m em 13/11/2019: sem direito adquirido


# Direito adquirido aparece para quem já tinha 35 anos em 2019
def test_direito_adquirido_homem_1955(s):
    j = _cenario(s, "1955-01-01", "1980-01-01", "2024-12-31", "07/1994", "12/2024")
    adq = [x for x in j["beneficios"]["itens"] if x.get("adquirido")]
    assert adq and all(x["cumpre"] for x in adq)
    com_fator = [x for x in adq if "com fator" in x["regra"]]
    assert com_fator and "Fator previdenciário" in com_fator[0]["fundamento"]


# Outros benefícios: 3 itens; pensão 1 dependente => 60%, 3 => 80%
def test_outros_e_dependentes(s):
    j = _cenario(s, "1958-03-01", "1985-01-01", "2024-12-31", "07/1994", "12/2024")
    o = j["beneficios"]["outros"]
    assert len(o) == 3
    pen1 = next(x for x in o if x["beneficio"].startswith("Pensão"))
    assert "60%" in pen1["fundamento"] and all(x["cumpre"] for x in o)  # 360 contribuições => graça 24 meses
    r = s.put(f"{U}/salarios/dib", json={"dib": "", "dependentes": 3}, timeout=60)
    assert r.status_code == 200 and r.json()["dependentes"] == 3
    pen3 = next(x for x in r.json()["beneficios"]["outros"] if x["beneficio"].startswith("Pensão"))
    assert "80%" in pen3["fundamento"] and "3 dependentes" in pen3["beneficio"]
    piso = r.json()["beneficios"]["piso"]
    assert pen3["valor"] > pen1["valor"] and (pen1["valor"] == piso or abs(pen3["valor"] / pen1["valor"] - 80 / 60) < 0.01)  # piso no salário mínimo
    assert s.get(f"{U}/salarios", timeout=60).json()["dependentes"] == 3  # persistido
    for bad in (0, 11):
        assert s.put(f"{U}/salarios/dib", json={"dib": "", "dependentes": bad}, timeout=60).status_code == 422


# PDF lista transições e outros benefícios
def test_pdf(s):
    link = s.post(f"{U}/salarios/relatorio-link", timeout=60).json()["url"]
    pdf = s.get(link if link.startswith("http") else f"{BASE}{link}", timeout=60)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    try:
        from pypdf import PdfReader
    except ImportError:
        pytest.skip("pypdf ausente")
    import re
    txt = re.sub(r"\s+", " ", " ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf.content)).pages))
    for t in ("Regra dos pontos", "Pedágio de 50%", "Pensão por morte", "Auxílio-acidente", "incapacidade temporária"):
        assert t in txt, t


# Sem tempo em 2019 e qualidade perdida: <=120 contribuições, última há mais de 12 meses
def test_qualidade_perdida(s):
    j = _cenario(s, "1975-05-01", "2015-01-01", "2024-06-30", "01/2015", "06/2024")
    it = j["beneficios"]["itens"]
    assert not any(x.get("adquirido") and x["cumpre"] for x in it)
    o = j["beneficios"]["outros"]
    assert len(o) == 3 and not any(x["cumpre"] for x in o)
    assert "perdeu a qualidade de segurado após 12 meses" in o[0]["requisitos"]


# Sem token: 401
def test_sem_auth():
    assert requests.put(f"{U}/salarios/dib", json={"dib": "", "dependentes": 2}, timeout=30).status_code in (401, 403)
