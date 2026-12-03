# Etapa 16: telas do escritório/empresa (captura, leitura, PPP, prova, guia da empresa) + carga oficial da base normativa (base-12)
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
OWNER = ("test_owner_desat@exemplo.com", "Teste123!")
ADMIN = ("alexmelem@hotmail.com", "Melem2003!")


def _login(email, pw):
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login falhou {email}: {r.status_code} {r.text[:200]}")
    return r.json()["session_token"]


@pytest.fixture(scope="module")
def owner():
    tok = _login(*OWNER)
    h = {"Authorization": f"Bearer {tok}"}
    mine = requests.get(f"{BASE_URL}/api/offices/mine", headers=h, timeout=30).json()
    assert mine, "dono sem escritório"
    h["X-Office-Id"] = mine[0]["office_id"]
    return h, mine[0]


@pytest.fixture(scope="module")
def admin():
    return {"Authorization": f"Bearer {_login(*ADMIN)}"}


@pytest.fixture(scope="module")
def empresa():
    email = f"test_emp_{uuid.uuid4().hex[:8]}@exemplo.com"
    r = requests.post(f"{BASE_URL}/api/auth/signup", json={"email": email, "password": "Teste123!", "name": "TEST Empresa User",
                                                           "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    o = requests.post(f"{BASE_URL}/api/offices", headers=h, json={"name": "TEST_Empresa Etapa16", "kind": "empresa"}, timeout=30)
    assert o.status_code == 200, o.text
    mine = requests.get(f"{BASE_URL}/api/offices/mine", headers=h, timeout=30).json()
    h["X-Office-Id"] = mine[0]["office_id"]
    return h, email, mine[0]


# Base normativa (carga oficial)
class TestNormas:
    def test_teto_2026_03(self, owner):
        r = requests.get(f"{BASE_URL}/api/normas/teto_contribuicao", params={"competencia": "2026-03"}, headers=owner[0], timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        print(d)
        assert d["valor"] == "8475.55"
        assert d.get("versao") == "base-12"

    def test_juros_simples(self, owner):
        r = requests.post(f"{BASE_URL}/api/office/calculos", headers=owner[0], json={"regra": "juros_simples_por_faixa",
                          "entradas": {"valor": "1000", "inicio": "2025-01", "fim": "2025-03"}}, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        print(str(d)[:800])
        assert "SELIC" in str(d).upper()
        assert d["versao_base"] == "base-12"

    def test_quarentena_sem_carga_oficial(self, admin):
        r = requests.get(f"{BASE_URL}/api/admin/normas/quarentena", headers=admin, timeout=30)
        assert r.status_code == 200, r.text
        print("quarentena:", len(r.json()), [x.get("serie") for x in r.json()][:10])
        assert len(r.json()) == 0


# Ferramentas do escritório
class TestTools:
    def test_captura_camada(self, owner):
        r = requests.post(f"{BASE_URL}/api/office/captura/avaliar", headers=owner[0],
                          json={"paginas": [{"camada_ocr": True, "confianca_bruta": "0.99"}] * 45}, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        print({k: v for k, v in d.items() if k != "paginas"}, d["paginas"][0])
        assert len(d["paginas"]) == 45
        assert str(d["paginas"][0]["confianca"]) in ("0.85", "0.850")

    def test_leitura_cnis_ppp(self, owner):
        r = requests.post(f"{BASE_URL}/api/office/leitura", headers=owner[0], json={"documento": "CNIS",
                          "leituras": {"CN-01": {"ancora": "conferencia_manual", "estado": "ok"}}}, timeout=30)
        assert r.status_code == 200 and r.json()["total"] == 48
        assert r.json()["estados"]["CN-01"] == "ok"
        r = requests.post(f"{BASE_URL}/api/office/leitura", headers=owner[0], json={"documento": "PPP_FORMAL+PPP_CONTEUDO", "leituras": {}}, timeout=30)
        assert r.status_code == 200 and r.json()["total"] == 58

    def test_ppp_analise(self, owner):
        p = {"inicio": "2010-01-01", "fim": "2012-12-31", "funcoes": ["soldador", "ajudante"],
             "agentes": [{"nome": "ruido", "especificacao": ""}, {"nome": "solvente", "especificacao": ""}], "tem_ppp": False}
        r = requests.post(f"{BASE_URL}/api/office/ppp/analise", headers=owner[0], json={"periodos": [p], "natureza": "imagem", "pontos": {}}, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert any(a["tipo"] == "mudanca_de_funcao_nao_separada" for a in d["achados"])
        ags = [a for pp in d["periodos"] for a in pp["agentes"]]
        assert any(a["agente"] == "solvente" and a["situacao"] == "falta_especificacao" for a in ags)

    def test_ppp_agente_inventado(self, owner):
        p = {"inicio": "2010-01-01", "fim": "2012-12-31", "funcoes": [], "agentes": [{"nome": "xyzinventado", "especificacao": ""}]}
        r = requests.post(f"{BASE_URL}/api/office/ppp/analise", headers=owner[0], json={"periodos": [p]}, timeout=30)
        print(r.status_code, r.text)
        assert r.status_code == 422

    def test_prova_substituta(self, owner):
        r = requests.post(f"{BASE_URL}/api/office/prova-substituta", headers=owner[0],
                          json={"periodos": [{"inicio": "2000-01-01", "fim": "2001-01-01", "tem_ppp": False}]}, timeout=30)
        assert r.status_code == 200
        rotas = r.json()["periodos"][0]["rotas"]
        assert [x["rota"] for x in rotas] == [f"RP-0{i}" for i in range(1, 8)]
        assert all(x["limite"] for x in rotas)

    def test_guia_escritorio_comum_403(self, owner):
        assert owner[1].get("kind", "escritorio") != "empresa"
        r = requests.get(f"{BASE_URL}/api/office/empresa/guia", headers=owner[0], timeout=30)
        assert r.status_code == 403


# Guia da empresa
class TestEmpresa:
    def test_guia_12_telas(self, empresa):
        r = requests.get(f"{BASE_URL}/api/office/empresa/guia", headers=empresa[0], timeout=30)
        assert r.status_code == 200, r.text
        t = r.json()["telas"]
        assert len(t) == 12 and t[0]["id"] == "B1-1"

    def test_guia_post_ok_e_cpf(self, empresa):
        r = requests.post(f"{BASE_URL}/api/office/empresa/guia", headers=empresa[0], json={"respostas": {"B1-1": "Sim, temos PGR"}}, timeout=30)
        assert r.status_code == 200
        assert r.json()["entrega"]["ordem"] == ["aviso", "botao_download"]
        r = requests.post(f"{BASE_URL}/api/office/empresa/guia", headers=empresa[0], json={"respostas": {"B1-1": "CPF 123.456.789-09"}}, timeout=30)
        assert r.status_code == 422
