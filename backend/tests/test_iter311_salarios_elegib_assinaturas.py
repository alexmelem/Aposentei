"""Iter311: elegibilidade por regra em salários, retestes do iter310, rotas retiradas e assinatura eletrônica do escritório.
Rode antes: python tests/ui_setup_iter302.py (consumidor TEST_ em /tmp/ui302.json). Não envia nada ao Autentique."""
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
    tok = json.load(open("/tmp/ui302.json"))["token"]
    x = requests.Session()
    x.headers.update({"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    yield x
    x.put(f"{U}/salarios", json={"itens": [], "regra": "ec103"}, timeout=30)
    x.put(f"{U}/periodos", json={"periodos": []}, timeout=30)


@pytest.fixture(scope="module")
def owner():
    r = requests.post(f"{BASE}/api/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("login do dono de teste falhou")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def per(s, periodos, nasc="", sexo=""):
    r = s.put(f"{U}/periodos", json={"periodos": periodos, "nascimento": nasc, "sexo": sexo}, timeout=30)
    assert r.status_code == 200, r.text
    return s.get(f"{U}/salarios", timeout=30).json()


def it(sid, c, v, emp, vin=""):
    return {"sid": sid, "competencia": c, "valor": v, "empresa": emp, "vinculo": vin}


# Elegibilidade: sem períodos nada cumpre; 36 anos até 2019 => direito adquirido cumpre (homem)
def test_elegibilidade_muda_com_periodos(s):
    j = per(s, [], "1960-01-01", "M")
    e = j["elegibilidade"]
    assert set(e) == {"ec103", "direito_adquirido", "pcd", "rural"}
    assert e["direito_adquirido"]["cumpre"] is False and e["direito_adquirido"]["texto"].startswith("Ainda não cumpre")  # iter312: texto novo
    j = per(s, [{"pid": "p1", "inicio": "1983-01-01", "fim": "2019-10-31", "empresa": "TEST_Longo"}], "1960-01-01", "M")
    e = j["elegibilidade"]
    assert e["direito_adquirido"]["cumpre"] is True, e["direito_adquirido"]
    assert e["ec103"]["cumpre"] is True and e["ec103"]["texto"].startswith("Cumpre:"), e["ec103"]  # idade 66 + 36 anos
    assert e["rural"]["cumpre"] is False


# Direito adquirido por idade: 65 anos até 13/11/2019 + 180 contribuições até lá
def test_direito_adquirido_por_idade(s):
    j = per(s, [{"pid": "p1", "inicio": "2000-01-01", "fim": "2016-12-31", "empresa": "TEST_Idade"}], "1950-05-01", "M")
    assert j["elegibilidade"]["direito_adquirido"]["cumpre"] is True, j["elegibilidade"]["direito_adquirido"]
    j = per(s, [{"pid": "p1", "inicio": "2000-01-01", "fim": "2016-12-31", "empresa": "TEST_Idade"}], "1970-05-01", "M")
    assert j["elegibilidade"]["direito_adquirido"]["cumpre"] is False


# Restaurar sem documento: 409 SC-06 e mantém os itens
def test_restaurar_sem_documento_409(s):
    per(s, [{"pid": "p1", "inicio": "2024-01-01", "fim": "2024-06-30", "empresa": "TEST_Alfa"}])
    s.put(f"{U}/salarios", json={"itens": [it("a1", "01/2024", 3000, "TEST_Alfa", "p1")], "regra": "ec103"}, timeout=30)
    r = s.post(f"{U}/salarios/restaurar", timeout=30)
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "SC-06", r.text
    assert len(s.get(f"{U}/salarios", timeout=30).json()["itens"]) == 1


# Preencher mínimo não soma sobre mês com salário sem vínculo
def test_minimo_nao_duplica(s):
    per(s, [{"pid": "p1", "inicio": "2024-01-01", "fim": "2024-06-30", "empresa": "TEST_Alfa"}])
    s.put(f"{U}/salarios", json={"itens": [it("a1", "01/2024", 3000, "TEST_Alfa", "p1"), it("x1", "02/2024", 3000, "", "")], "regra": "ec103"}, timeout=30)
    p = s.post(f"{U}/salarios/preencher-minimo", timeout=30).json()
    soma = {x["competencia"]: x["soma"] for x in p["resumo"]["linhas"]}
    assert soma["02/2024"] == 3000 and soma["03/2024"] == 1412.0, soma


# Desconsiderar segue o período: voltar a considerar em /periodos traz o salário de volta
def test_desconsiderar_sync_periodos(s):
    pers = [{"pid": "p1", "inicio": "2024-01-01", "fim": "2024-06-30", "empresa": "TEST_Alfa"}, {"pid": "p2", "inicio": "2024-03-01", "fim": "2024-03-31", "empresa": "TEST_Beta"}]
    per(s, pers)
    s.put(f"{U}/salarios", json={"itens": [it("a1", "01/2024", 3000, "TEST_Alfa", "p1"), it("b1", "03/2024", 2000, "TEST_Beta", "p2")], "regra": "ec103"}, timeout=30)
    assert s.post(f"{U}/salarios/desconsiderar-vinculo", json={"sid": "b1"}, timeout=30).json()["resumo"]["media"] == 3000
    cur = s.get(f"{U}/periodos", timeout=30).json()["periodos"]
    for p in cur:
        p["desconsiderar"] = False
    assert s.put(f"{U}/periodos", json={"periodos": cur}, timeout=30).status_code == 200
    assert s.get(f"{U}/salarios", timeout=30).json()["resumo"]["media"] == 2500


# Acima do teto pela soma do mês + alerta direito adquirido zerado
def test_acima_soma_e_alerta_zerado(s):
    per(s, [])
    j = s.put(f"{U}/salarios", json={"itens": [it("a1", "03/2024", 5000, "TEST_A"), it("b1", "03/2024", 3000, "TEST_B")], "regra": "direito_adquirido"}, timeout=30).json()
    l = j["resumo"]["linhas"][0]
    assert l["acima"] is True and l["soma"] == 8000
    assert any("zerada" in a for a in j["resumo"]["alertas"])


# Rotas retiradas: 404/410
@pytest.mark.parametrize("p", ["lawyers", "appointments", "mural", "doctor/orders", "laudos/orders", "protocolo"])
def test_rotas_retiradas(owner, p):
    assert requests.get(f"{BASE}/api/{p}", headers=owner, timeout=30).status_code in (404, 410)


# Assinatura eletrônica do escritório: GET, auth, validação de e-mail e PDF (sem chegar no Autentique)
def test_office_assinaturas(owner):
    assert requests.get(f"{BASE}/api/office/assinaturas", timeout=30).status_code == 401
    g = requests.get(f"{BASE}/api/office/assinaturas", headers=owner, timeout=30)
    assert g.status_code == 200 and isinstance(g.json()["itens"], list) and "disponivel" in g.json()
    pdf = ("a.pdf", b"%PDF-1.4 TEST_", "application/pdf")
    r = requests.post(f"{BASE}/api/office/assinaturas", headers=owner, files={"arquivo": pdf}, data={"signatarios": json.dumps([{"nome": "TEST_", "email": "x@"}])}, timeout=30)
    assert r.status_code in (422, 503) and r.json()["detail"]["codigo"] in ("AS-02", "AS-01"), r.text
    r = requests.post(f"{BASE}/api/office/assinaturas", headers=owner, files={"arquivo": ("a.pdf", b"nao pdf", "application/pdf")},
                      data={"signatarios": json.dumps([{"nome": "TEST_", "email": "delivered@resend.dev"}])}, timeout=30)
    assert r.status_code in (422, 503) and r.json()["detail"]["codigo"] in ("AS-03", "AS-01"), r.text
