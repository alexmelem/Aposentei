"""Iter318: melhor data do pedido, duração da pensão (cônjuge/união), regra proporcional EC 20/1998 e interligação sugerir (tempo/salários -> motores).
Pré: python tests/ui_setup_iter317.py (consumidor TEST_ novo). Rode com -n 0, na ordem. Depois: python tests/ui_setup_iter317.py limpar"""
import json
import os

import pytest
import requests
from dotenv import load_dotenv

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


def _cenario(s, nasc, periodos, lotes):
    assert s.put(f"{U}/periodos", json={"sexo": "M", "nascimento": nasc, "periodos": periodos}, timeout=60).status_code == 200
    assert s.put(f"{U}/salarios", json={"itens": [], "regra": "ec103"}, timeout=60).status_code == 200
    for lo in lotes:
        r = s.post(f"{U}/salarios/lote", json={"reajuste_pct": 0, **lo}, timeout=60)
        assert r.status_code == 200, r.text
    assert s.put(f"{U}/salarios/dib", json={"dib": "", "dependentes": 1, "conjuge_nascimento": "", "uniao_anos": 0}, timeout=60).status_code == 200
    return s.get(f"{U}/salarios", timeout=60).json()


P1 = lambda ini, fim: [{"pid": "p1", "inicio": ini, "fim": fim, "empresa": "TEST_Alfa"}]
L1 = lambda de, ate, v=3000: [{"de": de, "ate": ate, "valor": v, "empresa": "TEST_Alfa", "vinculo": "p1"}]


# Melhor data: quem já cumpre hoje tem valor, mês e série
def test_melhor_data_cumpre_hoje(s):
    j = _cenario(s, "1958-03-01", P1("1985-01-01", "2024-12-31"), L1("07/1994", "12/2024"))
    md = j["beneficios"]["melhor_data"]
    assert md and md["hoje"] and md["melhor"]["valor"] >= md["hoje"] and md["melhor"]["mes"]
    assert md["primeira"]["valor"] == md["hoje"] and len(md["serie"]) >= 20


# Melhor data: quem não cumpre hoje vê a primeira data (homem 1963, 1990-2026)
def test_melhor_data_nao_cumpre_hoje(s):
    j = _cenario(s, "1963-06-01", P1("1990-01-01", "2026-11-30"), L1("07/1994", "11/2026"))
    md = j["beneficios"]["melhor_data"]
    print(json.dumps({k: v for k, v in md.items() if k != "serie"}, ensure_ascii=False))
    assert md["hoje"] is None and md["primeira"] and md["primeira"]["valor"]
    assert md["melhor"]["espera_meses"] > 0


# Duração da pensão: tabela por idade do cônjuge e tempo de união
@pytest.mark.parametrize("nasc,uniao,esperado", [("1990-06-15", 5, "15 anos"), ("1990-06-15", 1, "4 meses"), ("1975-01-10", 5, "vitalícia"),
                                                 ("2006-01-10", 3, "3 anos"), ("1996-01-10", 3, "10 anos"), ("", 5, "Informe o nascimento")])
def test_pensao_duracao(s, nasc, uniao, esperado):
    r = s.put(f"{U}/salarios/dib", json={"dib": "", "conjuge_nascimento": nasc, "uniao_anos": uniao}, timeout=60)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["conjuge_nascimento"] == nasc and j["uniao_anos"] == uniao
    pen = [o for o in j["beneficios"]["outros"] if o["beneficio"].startswith("Pensão")][0]
    print(pen["duracao"])
    assert esperado in pen["duracao"]
    if nasc == "1990-06-15" and uniao == 5:
        assert "36 anos" in pen["duracao"]
    # persistiu e dependentes sem trocar os dados do cônjuge
    g = s.put(f"{U}/salarios/dib", json={"dib": "", "dependentes": 2}, timeout=60).json()
    assert g["conjuge_nascimento"] == nasc and g["dependentes"] == 2


def test_pensao_data_invalida(s):
    assert s.put(f"{U}/salarios/dib", json={"dib": "", "conjuge_nascimento": "15/06/1990"}, timeout=60).status_code == 422


# Regras antigas: homem 1950 com 49 anos de TC em 2019
def test_regras_antigas_1950(s):
    j = _cenario(s, "1950-01-01", P1("1970-01-01", "2019-11-13"), L1("07/1994", "11/2019"))
    adq = [x for x in j["beneficios"]["itens"] if x.get("adquirido")]
    print([(x["regra"], x["cumpre"]) for x in adq])
    assert adq and any(x["cumpre"] for x in adq)


# Proporcional EC 20/1998: tc98 = 25 anos, TC em 2019 = 32 anos, 61 anos em 2019
def test_proporcional_cumprida(s):
    j = _cenario(s, "1958-01-01", P1("1973-12-16", "2005-12-16"), L1("07/1994", "12/2005"))
    nomes = {x["regra"]: x for x in j["beneficios"]["itens"]}
    print(list(nomes))
    p = nomes.get("Direito adquirido: proporcional (EC 20/1998)")
    assert p and p["cumpre"] and p["adquirido"], p
    assert p["coeficiente"] and "fator" in p["fundamento"].lower()


# Esquemas das calculadoras de IR
@pytest.mark.parametrize("slug", ["isencao-ir-doenca-grave", "restituicao-teto"])
def test_esquemas(s, slug):
    r = s.get(f"{BASE}/api/motores/{slug}/esquema", timeout=30)
    assert r.status_code == 200 and r.json()["slug"] == slug and r.json().get("tabela")


# sugerir: tempos e nascimento do caso no requerimento-beneficio
def test_sugerir_tempos(s):
    _cenario(s, "1958-01-01", P1("1973-12-16", "2005-12-16"), L1("07/1994", "12/2005"))
    r = s.post(f"{BASE}/api/motores/requerimento-beneficio/sugerir", json={"dados": {}, "caso_id": "meu-caso"}, timeout=60)
    assert r.status_code == 200, r.text
    v = r.json()["valores"]
    print(v)
    assert v.get("nascimento") == "01/01/1958" and v.get("sexo") == "m"
    assert v.get("tempo_anos") == "32" and v.get("tempo_1998_anos", "").startswith("25") and v.get("tempo_2019_anos", "").startswith("32")
    assert v.get("media_atual")
    # campo preenchido pela pessoa não é trocado
    r2 = s.post(f"{BASE}/api/motores/requerimento-beneficio/sugerir", json={"dados": {"tempo_anos": "20", "nascimento": "02/02/1960"}, "caso_id": "meu-caso"}, timeout=60).json()
    assert "tempo_anos" not in r2["valores"]
    print("nascimento devolvido com campo preenchido:", r2["valores"].get("nascimento"))


# sugerir restituicao-teto: 2 vínculos na mesma competência acima do teto
def test_sugerir_restituicao_linhas(s):
    per = [{"pid": "p1", "inicio": "2020-01-01", "fim": "2026-11-30", "empresa": "TEST_Alfa"}, {"pid": "p2", "inicio": "2024-01-01", "fim": "2024-03-31", "empresa": "TEST_Beta"}]
    _cenario(s, "1970-01-01", per, [{"de": "01/2020", "ate": "11/2026", "valor": 6000, "empresa": "TEST_Alfa", "vinculo": "p1"},
                                    {"de": "01/2024", "ate": "03/2024", "valor": 4000, "empresa": "TEST_Beta", "vinculo": "p2"}])
    r = s.post(f"{BASE}/api/motores/restituicao-teto/sugerir", json={"dados": {}, "caso_id": "meu-caso"}, timeout=60)
    assert r.status_code == 200, r.text
    j = r.json()
    print(j["linhas"], j["fontes"].get("linhas"))
    comps = {x["competencia"] for x in j["linhas"]}
    assert comps == {"01/2024", "02/2024", "03/2024"} and len(j["linhas"]) == 6
    assert all(x["remuneracao"] and x["descontado"] for x in j["linhas"]) and "linhas" in j["fontes"]


# caso_id vazio (espaço sem caso aberto) não usa salários de ninguém; caso de outro = 404
def test_sugerir_restituicao_sem_caso(s):
    assert s.post(f"{BASE}/api/motores/restituicao-teto/sugerir", json={"dados": {}, "caso_id": "TEST_caso_alheio"}, timeout=60).status_code == 404
    j = s.post(f"{BASE}/api/motores/restituicao-teto/sugerir", json={"dados": {}, "caso_id": ""}, timeout=60).json()
    assert j["linhas"] == []


def test_sugerir_sem_auth():
    assert requests.post(f"{BASE}/api/motores/restituicao-teto/sugerir", json={"dados": {}, "caso_id": "meu-caso"}, timeout=30).status_code == 401
