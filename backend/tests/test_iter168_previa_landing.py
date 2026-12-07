# Iter168: prévia de serviços do visitante profissional (catálogo por perfil) e página web /api/conheca (serviços e planos por perfil)
import os
import re
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")
BASE_URL = (os.environ.get("EXPO_BACKEND_URL") or os.environ.get("EXPO_PUBLIC_BACKEND_URL")).rstrip("/")


@pytest.fixture(scope="module")
def html():
    r = requests.get(f"{BASE_URL}/api/conheca", timeout=30)
    assert r.status_code == 200
    return r.text


def _bloco(html, k):
    # dez/2026: cada perfil é um painel <div class='pn pn-k' id='perfil-k'> com temas (<details class='tema'>)
    m = re.search(rf"<div class='pn pn-{k}' id='perfil-{k}'>(.*?)(?=<div class='pn pn-|</section>)", html, re.S)
    assert m, f"painel perfil-{k} ausente"
    return m.group(1)


# Catálogo por perfil (fonte da vitrine e da prévia)
@pytest.mark.parametrize("perfil", ["escritorio", "contabil", "empresa"])
def test_catalogo_prof_tem_itens_com_creditos(perfil):
    r = requests.get(f"{BASE_URL}/api/catalogo?perfil={perfil}", timeout=30)
    assert r.status_code == 200
    itens = r.json().get("itens") or []
    assert len(itens) > 0, f"catalogo {perfil} vazio"
    for i in itens:
        assert i.get("slug") and i.get("nome")
    assert any(isinstance(i.get("creditos"), int) and i["creditos"] > 0 for i in itens)


def test_catalogo_escritorio_sem_faixas_antigas():
    j = requests.get(f"{BASE_URL}/api/catalogo?perfil=escritorio", timeout=30).json()
    assert "faixas_planos" not in j  # faixas antigas (R$ 399) removidas
    assert [p["nome"] for p in j["planos"]] == ["Recorrente Advogado", "Recorrente Escritório"]


# Página web: serviços por perfil (contábil 21 = 22 menos a peça judicial bloqueada)
@pytest.mark.parametrize("k,n", [("consumidor", 13), ("escritorio", 20), ("contabil", 21), ("empresa", 8)])
def test_conheca_blocos_perfil(html, k, n):
    b = _bloco(html, k)
    assert sum(int(x) for x in re.findall(r"<small>(\d+) serviços?</small>", b)) == n
    assert b.count("<div><b>") == n


def test_conheca_rotulos_novos_sem_termos_antigos(html):
    for t in ("Com o plano", "Para o seu cliente", "Para o seu escritório"):
        assert t in html, t
    for t in ("sem contar", "13 hipóteses"):
        assert t not in html, t


def test_conheca_servicos_section(html):
    assert "id='servicos'" in html


# Página web: planos Recorrentes (valores vindos de /api/catalogo, não fixos)
def test_conheca_planos(html):
    m = re.search(r"<section id='planos'>(.*?)</section>", html, re.S)
    assert m
    sec = m.group(1)
    assert "R$ 399" not in sec
    for perfil in ("escritorio", "contabil", "empresa"):
        for p in requests.get(f"{BASE_URL}/api/catalogo?perfil={perfil}", timeout=30).json()["planos"]:
            assert p["nome"] in sec, p["nome"]
    assert "Mensal:" in sec and "Anual:" in sec and "20% de desconto" in sec


def test_conheca_sem_placeholder_nem_termos_antigos(html):
    assert "{{" not in html
    low = html.lower()
    assert "assento" not in low
    assert "casos completos" not in low
