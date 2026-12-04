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

# Tabela 28: casos no anual e texto do crédito adicional
TAB28 = {"escritorio": (5, 75), "pro": (11, 50), "multi": (23, None)}


@pytest.mark.parametrize("plano", list(TAB28))
def test_exibicao_anual_tabela28(plano):
    casos, pct = TAB28[plano]
    d = c.exibicao_plano(plano, "anual")
    assert d["casos_completos"] == casos
    if pct is None:
        assert d["credito_adicional_texto"] is None and d["credito_adicional"] == 0
    else:
        assert d["credito_adicional_texto"] == f"mais crédito equivalente a {pct} por cento de um caso"


@pytest.mark.parametrize("plano,casos", [("escritorio", 5), ("pro", 10), ("multi", 20)])
def test_exibicao_mensal(plano, casos):
    d = c.exibicao_plano(plano, "mensal")
    assert d["casos_completos"] == casos and d["credito_adicional_texto"] is None


def test_parcela_anual_escritorio():
    assert c.exibicao_plano("escritorio", "anual")["parcela_anual"] == 319.92


def test_creditos_anual_arredondados_para_cima():
    # AR-02: 50*1.15=57.5 -> 58 ; 100 -> 115 ; 200 -> 230
    assert [c.creditos_ciclo(p, "anual") for p in ("escritorio", "pro", "multi")] == [58, 115, 230]


def test_faixas_planos_tem_anual_exibicao():
    import catalogo
    f = catalogo.faixas_planos(c.PLANOS)
    ops = {o["plano"]: o for o in f[1]["opcoes"]}
    assert ops["escritorio"]["anual_exibicao"]["casos_completos"] == 5
    assert ops["multi"]["anual_exibicao"]["casos_completos"] == 23


# Catálogo público do consumidor: serviço único sem preço anual; acompanhamento é assinatura com mensal e anual
def test_catalogo_precos_servicos():
    r = requests.get(f"{API}/catalogo?perfil=consumidor", timeout=30)
    assert r.status_code == 200
    it = {i["slug"]: i for i in r.json()["itens"]}
    assert it["relatorio-caso"]["modelo"] == "avulso" and it["relatorio-caso"]["preco_centavos"] == 9700
    assert not it["relatorio-caso"].get("preco_anual_centavos")
    a = it["acompanhamento-caso"]
    assert a["modelo"] == "assinatura" and a["preco_mensal_centavos"] == 1990 and a["preco_anual_centavos"] == 14900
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
    assert pl["escritorio"]["anual"] == 3839.0 and pl["escritorio"]["casos"] == 5 and pl["escritorio"]["creditos"] == 50
    assert pl["pro"]["anual"] == 7139.0 and pl["multi"]["anual"] == 12639.0
