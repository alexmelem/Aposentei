# iter210: página de valores (admin GET/PUT /api/admin/precos), propagação aos planos, Estúdio IA sem 'melhoria'
import os
import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
ORIG = {"planos": {"Básico": 49.9, "Intermediário": 149.9, "Pró": 229.9}, "usuario_extra": 49.9,
        "extras": {"marca_propria": 149, "peca": 60, "folha": 100, "ia": 129},
        "pacotes_ia": {"5": 49.9, "10": 99.8, "20": 199.6}}


def _login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def adm():
    h = _login("equipe@inssfacil.com", "EquipeINSS2026")
    yield h
    r = requests.put(f"{BASE}/admin/precos", json=ORIG, headers=h, timeout=30)  # restaura sempre
    assert r.status_code == 200, r.text


@pytest.fixture(scope="module")
def cli():
    return _login("teste@inssfacil.com", "teste123")


def _consumidor_planos():
    r = requests.get(f"{BASE}/consumidor/ilimitado", timeout=30)
    assert r.status_code == 200
    return {p["nivel"]: p for p in r.json()["planos"]}


# estrutura do GET e valores originais
def test_get_precos(adm):
    r = requests.get(f"{BASE}/admin/precos", headers=adm, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    print(d)
    assert d["planos"] == ORIG["planos"]
    assert d["descontos"] == {"mensal": 0, "semestral": 10, "anual": 20}
    assert d["usuario_extra"] == 49.9
    assert set(d["extras"]) == {"marca_propria", "peca", "folha", "ia"}
    assert {k: v["valor"] for k, v in d["extras"].items()} == ORIG["extras"]
    assert d["pacotes_ia"] == ORIG["pacotes_ia"]


# auth
def test_no_auth():
    assert requests.get(f"{BASE}/admin/precos", timeout=30).status_code in (401, 403)
    assert requests.put(f"{BASE}/admin/precos", json=ORIG, timeout=30).status_code in (401, 403)


def test_non_admin(cli):
    assert requests.get(f"{BASE}/admin/precos", headers=cli, timeout=30).status_code in (401, 403)
    assert requests.put(f"{BASE}/admin/precos", json={"planos": {"Básico": 1}}, headers=cli, timeout=30).status_code in (401, 403)


# consumidor plan tabela matches GET
def test_consumidor_tabela_match():
    p = _consumidor_planos()
    assert p["Básico"]["tabela_mensal"] == 49.9
    assert p["Intermediário"]["tabela_mensal"] == 149.9
    assert p["Pró"]["tabela_mensal"] == 229.9
    ciclos = {c["ciclo"]: c for c in p["Básico"]["ciclos"]}
    print(ciclos)
    assert ciclos["semestral"]["desconto"] == 10 and ciclos["anual"]["desconto"] == 20


# PUT altera, persiste, propaga
def test_put_and_propagate(adm):
    body = {"planos": {"Básico": 59.9, "Intermediário": 159.9, "Pró": 239.9}, "usuario_extra": 55.5,
            "extras": {"marca_propria": 150, "peca": 61, "folha": 101, "ia": 130},
            "pacotes_ia": {"5": 50, "10": 100, "20": 200}}
    r = requests.put(f"{BASE}/admin/precos", json=body, headers=adm, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["planos"] == body["planos"]
    assert d["usuario_extra"] == 55.5
    assert {k: v["valor"] for k, v in d["extras"].items()} == body["extras"]
    assert d["pacotes_ia"] == {"5": 50.0, "10": 100.0, "20": 200.0}
    g = requests.get(f"{BASE}/admin/precos", headers=adm, timeout=30).json()
    assert g["planos"] == body["planos"]
    p = _consumidor_planos()
    assert p["Básico"]["tabela_mensal"] == 59.9
    c = {x["ciclo"]: x for x in p["Básico"]["ciclos"]}
    assert c["anual"]["total"] == round(59.9 * 12 * 0.8, 2)
    assert c["semestral"]["total"] == round(round(59.9 * 0.9, 2) * 6, 2)
    # planos escritório (catálogo)
    cat = requests.get(f"{BASE}/catalogo", params={"perfil": "escritorio"}, timeout=30).json()
    pl = {x["nivel"]: x for x in cat["planos"]}
    print({k: (v["tabela_mensal"], v.get("assento_extra")) for k, v in pl.items()})
    assert pl["Pró"]["tabela_mensal"] == 239.9
    assert pl["Básico"]["assento_extra"] == 55.5


def test_partial_put(adm):
    r = requests.put(f"{BASE}/admin/precos", json={"planos": {"Básico": 49.9}}, headers=adm, timeout=30)
    assert r.status_code == 200
    d = r.json()
    assert d["planos"]["Básico"] == 49.9 and d["planos"]["Pró"] == 239.9  # outros intactos


# invalid values
def test_invalid_string(adm):
    before = requests.get(f"{BASE}/admin/precos", headers=adm, timeout=30).json()
    r = requests.put(f"{BASE}/admin/precos", json={"planos": {"Básico": "abc"}}, headers=adm, timeout=30)
    assert r.status_code == 400, r.text
    after = requests.get(f"{BASE}/admin/precos", headers=adm, timeout=30).json()
    assert before == after


def test_negative_rejected(adm):
    r = requests.put(f"{BASE}/admin/precos", json={"planos": {"Básico": -10}, "usuario_extra": -5, "extras": {"peca": -1}, "pacotes_ia": {"5": -3}}, headers=adm, timeout=30)
    print("negative ->", r.status_code, r.text[:300])
    d = requests.get(f"{BASE}/admin/precos", headers=adm, timeout=30).json()
    assert d["planos"]["Básico"] == 49.9 and d["usuario_extra"] == 55.5 and d["extras"]["peca"]["valor"] == 61 and d["pacotes_ia"]["5"] == 50.0
    assert r.status_code == 400, "negativos são ignorados silenciosamente (200) em vez de 400"


def test_partial_apply_on_error(adm):
    """planos válido + extras inválido: nada deveria mudar."""
    before = requests.get(f"{BASE}/admin/precos", headers=adm, timeout=30).json()
    r = requests.put(f"{BASE}/admin/precos", json={"planos": {"Intermediário": 777}, "extras": {"folha": "x"}}, headers=adm, timeout=30)
    assert r.status_code == 400
    after = requests.get(f"{BASE}/admin/precos", headers=adm, timeout=30).json()
    print("Intermediário after error:", after["planos"]["Intermediário"])
    assert after == before, "aplicação parcial em memória antes do erro (não persistida no db)"


def test_unknown_pacote_key(adm):
    r = requests.put(f"{BASE}/admin/precos", json={"pacotes_ia": {"abc": 10}}, headers=adm, timeout=30)
    assert r.status_code == 400


# Estúdio IA: kind=melhoria retorna erro (não gasta IA)
def test_studio_melhoria_rejected(adm):
    r = requests.post(f"{BASE}/admin/ai-studio/generate", json={"kind": "melhoria", "instruction": "TEST_ melhore o app"}, headers=adm, timeout=30)
    assert r.status_code == 400 and r.json()["detail"] == "tipo_invalido"


def test_restore(adm):
    r = requests.put(f"{BASE}/admin/precos", json=ORIG, headers=adm, timeout=30)
    assert r.status_code == 200
    d = r.json()
    assert d["planos"] == ORIG["planos"] and d["usuario_extra"] == 49.9
    assert {k: v["valor"] for k, v in d["extras"].items()} == ORIG["extras"] and d["pacotes_ia"] == ORIG["pacotes_ia"]
    assert _consumidor_planos()["Básico"]["tabela_mensal"] == 49.9
