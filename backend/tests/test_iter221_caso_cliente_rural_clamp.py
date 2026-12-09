# Iter221: caso ligado a cliente (POST /api/office/cases com client_id), rural só com tempo_rural_anos, piso de tempo_2019_anos, 'sm' no gráfico, versão do cache motor_autos.
import os, sys, hashlib
from datetime import date
import pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
import motores as M  # noqa: E402

HOJE = date(2026, 12, 10)
OWNER = {"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}


def _req(**d):
    return M.rodar("requerimento_beneficio", d, HOJE)


@pytest.fixture(scope="module")
def s():
    ses = requests.Session()
    r = ses.post(f"{BASE_URL}/api/auth/login", json=OWNER, timeout=20)
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code}")
    tok = r.json().get("session_token") or r.json().get("token")
    ses.headers.update({"Authorization": f"Bearer {tok}"})
    return ses


@pytest.fixture(scope="module")
def created():
    ids = {"clients": [], "cases": []}
    yield ids
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    for c in ids["cases"]:
        db.office_cases.delete_one({"case_id": c})
        db.case_events.delete_many({"case_id": c})
        db.case_heads.delete_one({"_id": c})
    for c in ids["clients"]:
        db.office_clients.delete_one({"client_id": c})


# Escritório: abrir caso para um cliente
class TestCasoCliente:
    def test_criar_caso_com_cliente(self, s, created):
        r = s.post(f"{BASE_URL}/api/office/clients", json={"name": "TEST_Cliente iter221", "contact": "x", "situation": "novo"})
        assert r.status_code == 200, r.text
        cli = r.json()["client_id"]
        created["clients"].append(cli)
        r = s.post(f"{BASE_URL}/api/office/cases", json={"title": "TEST_Caso iter221", "client_id": cli})
        assert r.status_code == 200, r.text
        cs = r.json()["case_id"]
        created["cases"].append(cs)
        rows = s.get(f"{BASE_URL}/api/office/cases").json()
        row = next(x for x in rows if x["case_id"] == cs)
        assert row["client_id"] == cli and row["title"] == "TEST_Caso iter221"

    def test_cliente_inexistente_404(self, s):
        r = s.post(f"{BASE_URL}/api/office/cases", json={"title": "TEST_Caso x", "client_id": "oc_naoexiste123"})
        assert r.status_code == 404 and r.json()["detail"] == "cliente_nao_encontrado"

    def test_caso_sem_cliente_ok(self, s, created):
        r = s.post(f"{BASE_URL}/api/office/cases", json={"title": "TEST_Caso sem cliente"})
        assert r.status_code == 200
        created["cases"].append(r.json()["case_id"])


# Rural só com tempo rural (sem média e sem tempo urbano)
class TestRuralSoTempoRural:
    def test_rural_sm(self):
        r = _req(beneficio="rural", sexo="m", nascimento="10/05/1964", tempo_rural_anos="16")
        l = [x for x in r["tabela"]["linhas"] if x[0].startswith("Aposentadoria rural")]
        assert l and l[0][2] == "salário mínimo" and l[0][3] == "R$ 1.621,00", r["tabela"]
        g = [p for p in r["grafico"] if p["regra"].startswith("Aposentadoria rural")]
        assert g and g[0]["sm"] is True and g[0]["valor"] == 1621.0

    def test_geral_sm_false(self):
        r = _req(beneficio="idade", sexo="f", nascimento="10/05/1960", tempo_anos="20", media_atual="3000")
        assert r["grafico"] and all(p["sm"] is False for p in r["grafico"])

    def test_rural_sem_tempo_rural_sem_estimativa(self):
        r = _req(beneficio="rural", sexo="m", nascimento="10/05/1964")
        assert not r.get("tabela")


# Piso do tempo em 13/11/2019: tc - meses desde a Reforma
class TestPisoTempo2019:
    def test_cnis_vale_como_esta(self):
        """Tempo até a Reforma do CNIS é usado como está (sem supor contribuição contínua)."""
        base = dict(beneficio="tempo", sexo="m", nascimento="10/05/1966", tempo_anos="35", media_atual="5000")
        a, b = _req(**base, tempo_2019_anos="32"), _req(**base)
        assert a["tabela"]["linhas"] != b["tabela"]["linhas"]
        assert "sem contribuição" in str(a)

    def test_continua_identificada(self):
        from datetime import date
        desde = M._meses(date(2019, 11, 13), date.today())
        r = _req(beneficio="tempo", sexo="m", nascimento="10/05/1966", tempo_anos=f"{(30 * 12 + desde) / 12:.2f}", tempo_2019_anos="30", media_atual="5000")
        assert "Contribuição contínua desde a Reforma" in str(r)

    def test_sem_cnis_avisa_suposicao(self):
        r = _req(beneficio="tempo", sexo="m", nascimento="10/05/1966", tempo_anos="42", media_atual="5000")
        assert "supomos que você contribuiu todo mês desde a Reforma" in str(r)

    def test_alto_limitado_ao_total(self):
        base = dict(beneficio="tempo", sexo="m", nascimento="10/05/1966", tempo_anos="30", media_atual="5000")
        assert _req(**base, tempo_2019_anos="99")["tabela"]["linhas"] == _req(**base, tempo_2019_anos="30")["tabela"]["linhas"]


# Cache motor_autos com versão do esquema
class TestCacheVersao:
    def test_codigo_usa_v(self):
        src = open("/app/backend/server.py", encoding="utf-8").read()
        assert '"docs": ids, "v": v_esq}' in src and src.count('"v": v_esq, "r"') == 2

    def test_prompt_tem_tempo_2019(self):
        p = M.prompt_leitura("requerimento_beneficio")
        assert "tempo_2019_anos" in p and len(hashlib.sha256(p.encode()).hexdigest()[:12]) == 12
