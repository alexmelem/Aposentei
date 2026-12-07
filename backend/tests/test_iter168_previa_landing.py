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
    m = re.search(rf"<details class='perfis' id='perfil-{k}'[^>]*>(.*?)</details>", html, re.S)
    assert m, f"bloco perfil-{k} ausente"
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


def test_catalogo_planos_minimo_399():
    r = requests.get(f"{BASE_URL}/api/catalogo?perfil=escritorio", timeout=30)
    ops = [o for f in (r.json().get("faixas_planos") or []) for o in (f.get("opcoes") or [])]
    assert ops and min(o["mensal"] for o in ops) == 399


# Página web: serviços por perfil
@pytest.mark.parametrize("k,n", [("consumidor", 13), ("escritorio", 20), ("contabil", 20), ("empresa", 7)])
def test_conheca_blocos_perfil(html, k, n):
    b = _bloco(html, k)
    assert f"({n})</summary>" in b
    assert b.count("<li>") == n
    precos = re.findall(r"<span class='pr'>(.*?)</span>", b)
    assert len(precos) == n
    if k == "consumidor":
        assert all(p.startswith("R$") or p == "Gratuito" for p in precos), precos
    else:
        assert all(re.fullmatch(r"\d+ créditos|Gratuito", p) for p in precos), precos


def test_conheca_servicos_section(html):
    assert "id='servicos'" in html


# Página web: planos da tabela de cobrança
@pytest.mark.parametrize("txt", [
    "R$ 399 por mês", "200 créditos por mês", "2 usuários ao mesmo tempo", "Usuário adicional: R$ 89 por mês", "Anual: R$ 3.830,40",
    "R$ 949 por mês", "600 créditos por mês", "6 usuários ao mesmo tempo", "Usuário adicional: R$ 69 por mês", "Anual: R$ 9.110,40",
    "R$ 1.549 por mês", "1.200 créditos por mês", "12 usuários ao mesmo tempo", "Usuário adicional: R$ 59 por mês", "Anual: R$ 14.870,40",
    "50 créditos por R$ 199", "150 créditos por R$ 499", "400 créditos por R$ 1.199"])
def test_conheca_planos(html, txt):
    m = re.search(r"<section id='planos'>(.*?)</section>", html, re.S)
    assert m and txt in m.group(1), txt


def test_conheca_sem_placeholder_nem_termos_antigos(html):
    assert "{{" not in html
    low = html.lower()
    assert "assento" not in low
    assert "casos completos" not in low
