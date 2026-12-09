# Iter223: Ficha do cliente — tempo (tc/tc_ec/tc98), pedido de acerto por vínculo, calculo-dados (prefill) e PDF de pendências.
import json, os, sys, uuid
from datetime import date
import pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
sys.path.insert(0, "/app/backend/tests")
load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
import ficha_cliente as F  # noqa: E402
from test_iter222_ficha_cliente import LEIT, HOJE, OWNER, _cnis_pdf, _up  # noqa: E402

KEEP = os.environ.get("KEEP_CLIENT") == "1"  # mantém o cliente para o teste de frontend


# Lógica pura: contagem de tempo e pedido pronto
class TestLogica:
    def test_tc_meses(self):
        r = F.analisar(LEIT, HOJE)
        # Alfa 12 meses - 08/2022 abaixo do mínimo (pós-Reforma) = 11; Beta 4; Gama 1
        assert r["tc_meses"] == 16 and r["tc_ec_meses"] == 1 and r["tc98_meses"] == 0

    def test_tc98_e_abaixo_min_antes_reforma_conta(self):
        leit = {"vinculos": [{"empregador": "X", "inicio": "01/01/1998", "fim": "31/12/1999",
                              "remuneracoes": [{"competencia": f"{m:02d}/{y}", "valor": 50.0 if (y, m) == (1998, 6) else 500.0} for y in (1998, 1999) for m in range(1, 13)]}]}
        r = F.analisar(leit, HOJE)
        assert r["tc_meses"] == 24 and r["tc_ec_meses"] == 24 and r["tc98_meses"] == 12

    def test_pedido_por_pendencia(self):
        vs = {v["id"]: v for v in F.analisar(LEIT, HOJE)["vinculos"]}
        assert "extemporâneos" in vs[1]["pedido"] and "data de saída" in vs[1]["pedido"] and "TEST Empresa Beta" in vs[1]["pedido"]
        assert "abaixo do mínimo" in vs[0]["pedido"] and "remunerações que faltam" in vs[0]["pedido"] and "31/12/2022" in vs[0]["pedido"]
        assert next(v for v in F.analisar(LEIT, HOJE, [0])["vinculos"] if v["id"] == 0)["pedido"] is None

    def test_relatorio(self):
        rel = F.relatorio("TEST", F.analisar(LEIT, HOJE, [2]))
        assert rel["resumo"][2]["valor"] == "2" and len(rel["tabela"]["linhas"]) == 3
        assert any(i["rotulo"] == "Pedido pronto para o Meu INSS" for b in rel["blocos"] for i in b["itens"])
        assert any(a["nivel"] == "ok" and "regularizado" in a["texto"] for a in rel["achados"])


@pytest.fixture(scope="module")
def s():
    ses = requests.Session()
    r = ses.post(f"{BASE_URL}/api/auth/login", json=OWNER, timeout=20)
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code}")
    ses.headers.update({"Authorization": f"Bearer {r.json().get('session_token') or r.json().get('token')}"})
    return ses


def _novo(s, nome):
    r = s.post(f"{BASE_URL}/api/office/clients", json={"name": nome, "contact": "x", "situation": "novo"})
    assert r.status_code == 200, r.text
    return r.json()["client_id"]


def _apaga(cid):
    DB.office_client_docs.delete_many({"client_id": cid})
    DB.office_client_cnis.delete_many({"client_id": cid})
    DB.office_clients.delete_one({"client_id": cid})


@pytest.fixture(scope="module")
def cli(s):
    cid = _novo(s, "TEST_Cliente Calculo iter223")
    assert _up(s, cid, "cnis", _cnis_pdf(), "TEST_cnis.pdf", "application/pdf").status_code == 200
    r = s.post(f"{BASE_URL}/api/office/clients/{cid}/cnis/ler", timeout=180)
    assert r.status_code == 200, r.text
    yield cid, r.json()
    if KEEP:
        json.dump({"cid": cid}, open("/tmp/iter223_cli.json", "w"))
    else:
        _apaga(cid)


# Endpoints: ficha com pedido, calculo-dados, pendencias.pdf
class TestApi:
    def test_ficha_pedido_e_tempo(self, cli):
        cid, j = cli
        vs = j["cnis"]["vinculos"]
        print("vinculos:", [(v["empregador"], v["status"], v["meses"]) for v in vs])
        pend = [v for v in vs if v["status"] != "ok"]
        assert pend and all(v["pedido"] and v["pedido"].startswith("Solicito") for v in pend)
        beta = vs[0]
        assert "extemporâneos" in beta["pedido"] and "CNPJ" in beta["pedido"]

    def test_calculo_dados(self, s, cli):
        cid, _ = cli
        r = s.get(f"{BASE_URL}/api/office/clients/{cid}/calculo-dados", timeout=60)
        assert r.status_code == 200, r.text
        j = r.json()
        print("calculo-dados:", j)
        assert j["cliente"] == "TEST_Cliente Calculo iter223"
        d, p = j["dados"], j["prefill"]
        assert d["nascimento"] == "15/04/1975" and p["nascimento"] == "1975-04-15"
        assert p["tc"] == 12 and p["tc_ec"] == 0  # Alfa 10 - 1 abaixo do mínimo + Beta 3
        assert d["tempo_anos"] == "1,00" and d["tempo_2019_anos"] == "0,00" and "tempo_1998_anos" not in d
        nominal = (2500 * 8 + 600 + 3000 * 3) / 12
        assert p["media_centavos"] and p["media_centavos"] / 100 >= nominal  # corrigida pelo INPC
        assert d["media_atual"] == f"{p['media_centavos'] / 100:.2f}".replace(".", ",")
        assert any("pendência" in a for a in j["avisos"]) and any("sexo" in a for a in j["avisos"])

    def test_calculo_dados_sem_cnis_fc07(self, s):
        cid = _novo(s, "TEST_Cliente SemCnis iter223")
        try:
            r = s.get(f"{BASE_URL}/api/office/clients/{cid}/calculo-dados")
            assert r.status_code == 422 and r.json()["detail"]["codigo"] == "FC-07"
            r = s.get(f"{BASE_URL}/api/office/clients/{cid}/pendencias.pdf")
            assert r.status_code == 422 and r.json()["detail"]["codigo"] == "FC-07"
        finally:
            _apaga(cid)
        assert s.get(f"{BASE_URL}/api/office/clients/cli_naoexiste/calculo-dados").status_code == 404

    def test_pdf_header_e_token(self, s, cli):
        cid, _ = cli
        r = s.get(f"{BASE_URL}/api/office/clients/{cid}/pendencias.pdf", timeout=60)
        assert r.status_code == 200, r.text[:300]
        assert r.content[:4] == b"%PDF" and r.headers["content-type"].startswith("application/pdf") and len(r.content) > 2000
        tok = s.headers["Authorization"].split(" ", 1)[1]
        r2 = requests.get(f"{BASE_URL}/api/office/clients/{cid}/pendencias.pdf", params={"token": tok}, timeout=60)
        assert r2.status_code == 200 and r2.content[:4] == b"%PDF"
        open("/tmp/iter223_pend.pdf", "wb").write(r.content)
        assert requests.get(f"{BASE_URL}/api/office/clients/{cid}/pendencias.pdf", timeout=30).status_code in (401, 403)

    def test_isolamento(self, cli):
        cid, _ = cli
        email = f"test_ficha223_{uuid.uuid4().hex[:8]}@example.org"
        r = requests.post(f"{BASE_URL}/api/auth/signup", json={"email": email, "password": "Senha12345!", "name": "TEST Iso223", "phone": "11987654321", "accept_terms": True})
        if r.status_code != 200:
            pytest.skip(f"signup indisponível {r.status_code}")
        h = {"Authorization": f"Bearer {r.json()['session_token']}"}
        oid = None
        try:
            e = requests.post(f"{BASE_URL}/api/espacos", json={"catalogo": "escritorio", "nome": "TEST Iso223 Esc"}, headers=h)
            assert e.status_code == 200, e.text
            oid = e.json()["office_id"]
            assert requests.get(f"{BASE_URL}/api/office/clients/{cid}/calculo-dados", headers=h).status_code == 404
            assert requests.get(f"{BASE_URL}/api/office/clients/{cid}/pendencias.pdf", headers=h).status_code == 404
        finally:
            if oid:
                for c in ("office_clients", "office_members", "acesso_espaco_log", "read_log", "subscriptions"):
                    DB[c].delete_many({"office_id": oid})
                DB.offices.delete_one({"office_id": oid})
            u = DB.users.find_one({"email": email})
            if u:
                DB.acesso_espaco_log.delete_many({"user_id": u["user_id"]})
                DB.registros_declarados.delete_many({"user_id": u["user_id"]})
                DB.users.delete_one({"_id": u["_id"]})

    def test_servicos_escritorio(self, s):
        r = s.get(f"{BASE_URL}/api/espaco/servicos")
        assert r.status_code == 200
        sv = {x["slug"]: x.get("pode") for x in r.json().get("servicos", [])}
        print("simulacao/requerimento:", {k: sv.get(k, "AUSENTE") for k in ("simulacao-aposentadoria", "simulacao-aposentadoria-trabalhador", "requerimento-beneficio", "requerimento-beneficio-trabalhador")})
