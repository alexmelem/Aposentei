"""Iter309: Tempo de contribuição — regras avaliadas, deficiência com data de início (art. 70-E), tipos professor/rural, TP-05, PDF.
Requer /tmp/ui302.json (python backend/tests/ui_setup_iter302.py). Usa o caso 'meu-caso' do consumidor TEST_."""
import io
import json
import os

import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
TOK = json.load(open("/tmp/ui302.json"))["token"]
URL = f"{BASE}/casos/meu-caso/periodos"


@pytest.fixture(scope="module")
def s():
    x = requests.Session()
    x.headers.update({"Authorization": f"Bearer {TOK}", "Content-Type": "application/json"})
    yield x
    x.put(URL, json={"modo": "periodos", "periodos": []})


def per(pid, ini, fim, tipo="comum", **kw):
    return {"pid": pid, "inicio": ini, "fim": fim, "empresa": f"TEST_{pid}", "tipo": tipo, "grau": kw.pop("grau", ""), **kw}


def put(s, **b):
    body = {"modo": "periodos", "periodos": [], "tempo_direto_dias": 0, "nascimento": "", "sexo": "", "deficiencia_alvo": "", **b}
    return s.put(URL, json=body)


def regra(j, prefix):
    return next(r for r in j["resumo"]["regras"] if r["regra"].startswith(prefix))


# Regras: homem 1955 rural 1990-2005 -> Rural por idade cumpre e é a melhor
def test_rural_por_idade_melhor(s):
    r = put(s, nascimento="1955-03-10", sexo="M", periodos=[per("r1", "1990-01-01", "2005-12-31", "rural")])
    assert r.status_code == 200, r.text
    j = r.json()
    rr = regra(j, "Rural por idade")
    assert rr["cumpre"] is True and rr["falta"] == ""
    assert j["resumo"]["melhor"] == "Rural por idade"
    assert regra(j, "Idade urbana")["cumpre"] is False
    assert "anos de contribuição" in regra(j, "Idade urbana")["falta"]
    # persistência
    g = s.get(URL).json()
    assert g["periodos"][0]["tipo"] == "rural" and g["resumo"]["melhor"] == "Rural por idade"


# Professor: mulher 1965 com 26 anos de magistério -> Professor cumpre
def test_professor(s):
    j = put(s, nascimento="1965-01-01", sexo="F", periodos=[per("p1", "1998-01-01", "2024-12-31", "professor")]).json()
    p = regra(j, "Professor")
    assert p["cumpre"] is True, p
    assert j["periodos"][0]["tipo"] == "professor" and j["periodos"][0]["indice"] == 1.0


# Sem nascimento: falta cita "informe o nascimento"
def test_sem_nascimento(s):
    j = put(s, sexo="M", periodos=[per("c1", "2000-01-01", "2010-12-31")]).json()
    assert "informe o nascimento" in regra(j, "Idade urbana")["falta"]
    assert j["resumo"]["melhor"] is None


# Art. 70-E: antes de def_inicio índice "sem deficiência", depois o do grau
def test_fator_antes_depois_def_inicio(s):
    base = dict(sexo="M", deficiencia_alvo="grave")
    full = put(s, **base, periodos=[per("d1", "2010-01-01", "2019-12-31", deficiencia="grave")]).json()["resumo"]["tempo"]["dias"]
    none = put(s, **base, periodos=[per("d1", "2010-01-01", "2019-12-31")]).json()["resumo"]["tempo"]["dias"]
    mid = put(s, **base, periodos=[per("d1", "2010-01-01", "2019-12-31", deficiencia="grave", def_inicio="2015-01-01")]).json()
    assert full == 3652 and none == int(3652 * 0.71) or abs(none - 2593) <= 1
    assert none < mid["resumo"]["tempo"]["dias"] < full
    assert mid["periodos"][0]["def_inicio"] == "2015-01-01"
    pdi = regra(mid, "Pessoa com deficiência por idade")
    assert pdi["tempo"] == pytest.approx(1826 / 365.25, abs=0.1)
    assert any(r["regra"] == "Pessoa com deficiência grave por tempo" for r in mid["resumo"]["regras"])


# TP-05: datas inexistentes em nascimento e def_inicio -> 422 e GET continua 200
@pytest.mark.parametrize("campo", ["nascimento", "def_inicio", "fim"])
def test_tp05(s, campo):
    p = per("x1", "2010-01-01", "2012-01-01", deficiencia="leve", def_inicio="2011-01-01")
    b = {"nascimento": "1960-01-01", "periodos": [p]}
    if campo == "nascimento":
        b["nascimento"] = "1960-02-31"
    else:
        p[campo] = "2011-02-30"
    r = put(s, **b)
    assert r.status_code == 422, r.text
    assert r.json()["detail"]["codigo"] == "TP-05"
    assert s.get(URL).status_code == 200


# PDF inclui regras avaliadas e índice com vírgula
def test_pdf_regras(s):
    put(s, nascimento="1955-03-10", sexo="M", periodos=[per("r1", "1990-01-01", "2005-12-31", "rural"), per("e1", "1980-01-01", "1989-12-31", "especial", grau="25")])
    u = s.post(f"{URL}/relatorio-link").json()["url"]
    r = requests.get(BASE.rsplit("/api", 1)[0] + u)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    from pypdf import PdfReader
    txt = " ".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(r.content)).pages)
    print(txt[:3000])
    assert "Rural por idade" in txt
    assert "1,4" in txt
    assert "Professor" in txt
