# Iteração 119: exibição dos planos (Tabela 28 / AR-05), catálogo do escritório e preços dos serviços (único x assinatura)
import os
import sys

import pytest
import requests

sys.path.insert(0, "/app/backend")
import cobranca as c  # noqa: E402

BASE_URL = os.environ.get("EXPO_BACKEND_URL", os.environ.get("EXPO_PUBLIC_BACKEND_URL", "")).rstrip("/")
if not BASE_URL:
    for line in open("/app/frontend/.env"):
        if line.startswith("EXPO_PUBLIC_BACKEND_URL=") or line.startswith("EXPO_BACKEND_URL="):
            BASE_URL = line.split("=", 1)[1].strip().strip('"').rstrip("/")
API = f"{BASE_URL}/api"

# dez/2026: escada antiga (cobranca.PLANOS escritorio/pro/multi, R$ 399/949/1.549) segue no código só para assinaturas legadas;
# a exibição é coerente com os números do próprio PLANOS (casos = créditos // CREDITOS_POR_CASO; anual = 12 x mensal x 0,8)
@pytest.mark.parametrize("plano", ["escritorio", "pro", "multi"])
def test_exibicao_anual_coerente(plano):
    d = c.exibicao_plano(plano, "anual")
    P = c.PLANOS[plano]
    assert d["casos_completos"] == P["creditos"] // c.CREDITOS_POR_CASO == P["casos"]
    assert abs(d["anual"] - round(P["mensal"] * 12 * 0.8, 2)) < 0.01 and abs(d["parcela_anual"] - round(d["anual"] / 12, 2)) < 0.01
    sobra = P["creditos"] - d["casos_completos"] * c.CREDITOS_POR_CASO
    assert d["credito_adicional"] == sobra and (d["credito_adicional_texto"] is None) == (sobra == 0)


@pytest.mark.parametrize("plano", ["escritorio", "pro", "multi"])
def test_exibicao_mensal(plano):
    d = c.exibicao_plano(plano, "mensal")
    assert d["casos_completos"] == c.PLANOS[plano]["casos"]  # dez/2026: o mensal também mostra a sobra de crédito


def test_creditos_ciclo_anual():
    assert [c.creditos_ciclo(p, "anual") for p in ("escritorio", "pro", "multi")] == [c.PLANOS[p]["creditos"] for p in ("escritorio", "pro", "multi")]


# planos à venda hoje no catálogo do escritório: Recorrente Advogado / Recorrente Escritório (sem faixas_planos)
def test_catalogo_escritorio_planos_recorrentes():
    j = requests.get(f"{API}/catalogo?perfil=escritorio", timeout=30).json()
    assert "faixas_planos" not in j
    nomes = [p["nome"] for p in j["planos"]]
    assert nomes == ["Recorrente Advogado", "Recorrente Escritório"], nomes
    for p in j["planos"]:
        cic = {x["ciclo"]: x for x in p["ciclos"]}
        assert cic["mensal"]["por_mes"] == p["tabela_mensal"] and cic["anual"]["desconto"] == 20 and abs(cic["anual"]["total"] - p["anual"]) < 0.01


# Catálogo público do consumidor: serviço único sem preço anual; acompanhamento é assinatura com mensal e anual
def test_catalogo_precos_servicos():
    r = requests.get(f"{API}/catalogo?perfil=consumidor", timeout=30)
    assert r.status_code == 200
    it = {i["slug"]: i for i in r.json()["itens"]}
    assert it["relatorio-caso"]["modelo"] == "avulso" and it["relatorio-caso"]["preco_centavos"] == 2100  # 3 créditos x R$ 7
    assert not it["relatorio-caso"].get("preco_anual_centavos")
    a = it["acompanhamento-caso"]
    assert a["modelo"] == "assinatura" and a["preco_mensal_centavos"] == 1990 and a["preco_anual_centavos"] == round(1990 * 12 * (100 - a.get("desconto_anual", 15)) / 100)
    assert it["diagnostico-caso"]["modelo"] == "gratuito"


# Escritório logado: /office/billing devolve o catálogo de planos usado pela tela /planos
def test_office_billing_catalogo():
    s = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if s.status_code != 200:
        pytest.skip(f"login falhou {s.status_code}")
    h = {"Authorization": f"Bearer {s.json()['session_token']}"}
    offs = requests.get(f"{API}/offices/mine", headers=h, timeout=30).json()
    assert offs, "sem escritório"
    h["X-Office-Id"] = offs[0]["office_id"]
    b = requests.get(f"{API}/office/billing", headers=h, timeout=30)
    assert b.status_code == 200
    pl = b.json()["catalogo"]["planos"]
    for k in ("escritorio", "pro", "multi"):  # catálogo legado da tela de cobrança: mesmo que cobranca.PLANOS
        assert pl[k]["anual"] == c.PLANOS[k]["anual"] and pl[k]["creditos"] == c.PLANOS[k]["creditos"] and pl[k]["casos"] == c.PLANOS[k]["casos"]
