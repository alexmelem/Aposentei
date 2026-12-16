"""Iter308: Tempo de contribuição (/api/casos/{id}/periodos) via URL pública: índice especial por grau, projeção, deficiência, PDF.
Uso: python ui_setup_iter302.py (cria consumidor TEST_ em /tmp/ui302.json) antes; a fixture apaga o registro casos_periodos no fim."""
import io
import json
import os

import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
U = f"{BASE}/casos/meu-caso/periodos"


def P(pid, ini, fim, tipo="comum", grau="", deficiencia="", indice=1.0):
    return {"pid": pid, "inicio": ini, "fim": fim, "empresa": f"TEST_{pid}", "tipo": tipo, "grau": grau, "deficiencia": deficiencia, "indice": indice,
            "origem": "manual", "documento": "", "pagina": "", "ajustado": True}


@pytest.fixture(scope="module")
def s():
    d = json.load(open("/tmp/ui302.json"))
    x = requests.Session()
    x.headers.update({"Authorization": f"Bearer {d['token']}", "Content-Type": "application/json"})
    yield x
    x.put(U, json={"modo": "periodos", "periodos": [], "tempo_direto_dias": 0, "nascimento": "", "sexo": "", "deficiencia_alvo": ""})


def put(s, **kw):
    body = {"modo": "periodos", "periodos": [], "tempo_direto_dias": 0, "nascimento": "", "sexo": "M", "deficiencia_alvo": "", **kw}
    return s.put(U, json=body, timeout=30)


# Leitura inicial e tabela de índices
def test_get_idx_table(s):
    r = s.get(U, timeout=30)
    assert r.status_code == 200, r.text
    assert r.json()["idx_especial"] == {"M": {"15": 2.33, "20": 1.75, "25": 1.4}, "F": {"15": 2.0, "20": 1.5, "25": 1.2}}


# Especial: índice vem do grau + sexo, ignorando o índice digitado
@pytest.mark.parametrize("sexo,grau,esp", [("M", "15", 2.33), ("M", "20", 1.75), ("M", "25", 1.4), ("F", "15", 2.0), ("F", "20", 1.5), ("F", "25", 1.2)])
def test_especial_indice_por_grau(s, sexo, grau, esp):
    r = put(s, sexo=sexo, periodos=[P("e1", "2010-01-01", "2014-12-31", "especial", grau, indice=9.9)])
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["periodos"][0]["indice"] == esp
    t = j["resumo"]["tempo"]
    assert t["projetado"] is True and t["dias_sem"] == 1826
    assert abs(t["dias"] - round(1826 * esp)) <= 1


def test_especial_sem_grau_tp02(s):
    r = put(s, periodos=[P("e1", "2010-01-01", "2014-12-31", "especial", "")])
    assert r.status_code == 422 and "TP-02" in r.text


# Conversão só até 13/11/2019
def test_especial_pos_ec103_nao_converte(s):
    j = put(s, periodos=[P("e1", "2019-11-14", "2020-11-13", "especial", "25")]).json()
    assert j["resumo"]["tempo"]["projetado"] is False and j["resumo"]["tempo"]["dias"] == j["resumo"]["tempo"]["dias_sem"]


# Deficiência: período sem deficiência, alvo grave, homem -> 0,71
def test_deficiencia_grave_fator_071(s):
    j = put(s, deficiencia_alvo="grave", periodos=[P("c1", "2010-01-01", "2019-12-31")]).json()
    t = j["resumo"]["tempo"]
    assert t["dias_sem"] == 3652 and abs(t["dias"] / t["dias_sem"] - 0.71) < 0.002
    assert t["necessario"] == "25 anos (deficiência grave)" and t["projetado"] is True


def test_deficiencia_mulher_leve_periodo_grave(s):
    j = put(s, sexo="F", deficiencia_alvo="leve", periodos=[P("c1", "2010-01-01", "2010-12-31", deficiencia="grave")]).json()
    t = j["resumo"]["tempo"]
    assert abs(t["dias"] - round(365 * 1.4)) <= 1 and t["necessario"] == "28 anos (deficiência leve)"


# Relatório PDF com e sem projeção
def test_pdf_com_e_sem_projecao(s):
    put(s, periodos=[P("e1", "2010-01-01", "2014-12-31", "especial", "25")])
    r = s.post(f"{U}/relatorio-link", timeout=30)
    assert r.status_code == 200
    pdf = requests.get(BASE.rsplit("/api", 1)[0] + r.json()["url"], timeout=60)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    from pypdf import PdfReader
    txt = "".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf.content)).pages)
    assert "TEMPO COM PROJEÇÃO" in txt.upper() and "TEMPO SEM PROJEÇÃO" in txt.upper()


def test_pdf_ticket_invalido_401(s):
    assert requests.get(f"{BASE}/periodos/pdf/abc", timeout=30).status_code == 401


def test_sem_auth_401():
    assert requests.get(U, timeout=30).status_code in (401, 403)


# Data inexistente (31/02) passa no pattern: não pode quebrar a tela
def test_nascimento_data_invalida_nao_500(s):
    r = put(s, nascimento="1980-02-31")
    ok = r.status_code in (200, 422)
    g = s.get(U, timeout=30)
    put(s)  # restaura
    assert ok and g.status_code == 200, f"PUT {r.status_code} GET {g.status_code}"


def test_direto_e_nascimento_persistem(s):
    put(s, modo="direto", tempo_direto_dias=5000, nascimento="1960-05-10")
    j = s.get(U, timeout=30).json()
    assert j["modo"] == "direto" and j["tempo_direto_dias"] == 5000 and j["nascimento"] == "1960-05-10" and j["resumo"]["idade"]["anos"] == 66
