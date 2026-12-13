# Iter259: comparativo de planos (dados do /office/billing) e office_id no /office/crm/estado
import os
import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
OWNER = {"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}


@pytest.fixture(scope="module")
def ctx():
    r = requests.post(f"{API}/auth/login", json=OWNER, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code}")
    tok = r.json()["session_token"]
    h = {"Authorization": f"Bearer {tok}"}
    oid = requests.get(f"{API}/offices/mine", headers=h, timeout=30).json()[0]["office_id"]
    return {"h": h, "oid": oid}


# CRM estado: office_id presente e igual ao escritório do dono
def test_crm_estado_office_id(ctx):
    r = requests.get(f"{API}/office/crm/estado", headers={**ctx["h"], "X-Office-Id": ctx["oid"]}, timeout=30)
    assert r.status_code == 200
    d = r.json()
    print(d)
    assert d["office_id"] == ctx["oid"]
    assert d["pode"] is True
    assert d["ativo"] is False


# Catálogo: três planos com preço/usuários/créditos esperados
def test_billing_catalogo_planos(ctx):
    r = requests.get(f"{API}/office/billing", headers={**ctx["h"], "X-Office-Id": ctx["oid"]}, timeout=30)
    assert r.status_code == 200
    b = r.json()
    ps = b["catalogo"]["ilimitados"]
    print([(p["plano"], p["nivel"], p["tabela_mensal"], p["assentos"], p["limite_mes"]) for p in ps])
    print("marca_propria", b["catalogo"].get("marca_propria"), "peca", b["catalogo"].get("peca"), "ia", b["catalogo"].get("ia_preco"), "folha", b["catalogo"].get("folha"))
    assert [p["tabela_mensal"] for p in ps] == [49.90, 149.90, 229.90]
    assert [p["assentos"] for p in ps] == [1, 3, 5]
    assert [p["limite_mes"] for p in ps] == [5, 10, 20]
    assert ps[1]["plano"].endswith("_inter") and ps[2]["plano"].endswith("_pro")
