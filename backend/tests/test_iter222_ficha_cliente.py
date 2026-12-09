# Iter222: Ficha do cliente do escritório — lógica pura (ficha_cliente.analisar/checklist/sm_de) e endpoints (ficha, docs, cnis/ler, regularizado, isolamento).
import io, os, sys, uuid
from datetime import date
import pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
import ficha_cliente as F  # noqa: E402

HOJE = date(2026, 12, 10)
OWNER = {"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d4944415478da63f8ffff3f0005fe02fea7d6a4d30000000049454e44ae426082")


def _comp_list(y, m0, m1, skip=(), vals=None):
    out = []
    for m in range(m0, m1 + 1):
        if m in skip:
            continue
        out.append({"competencia": f"{m:02d}/{y}", "valor": (vals or {}).get(m, 3000.0), "indicadores": []})
    return out


LEIT = {"nascimento": "01/01/1970", "vinculos": [
    {"empregador": "TEST Empresa Alfa", "inicio": "01/01/2022", "fim": "31/12/2022", "indicadores": [],
     "remuneracoes": _comp_list(2022, 1, 12, skip=(5,), vals={1: 300.0, 8: 500.0})},
    {"empregador": "TEST Empresa Beta", "inicio": "01/03/2023", "fim": "", "indicadores": ["PEXT"], "remuneracoes": _comp_list(2023, 3, 6)},
    {"empregador": "TEST Empresa Gama", "inicio": "01/01/2018", "fim": "", "indicadores": [], "remuneracoes": []},
]}


# Lógica pura: linha do tempo, pendências, remunerações mês a mês
class TestLogica:
    def test_ordem_e_status(self):
        r = F.analisar(LEIT, HOJE)
        nomes = [v["empregador"] for v in r["vinculos"]]
        assert nomes == ["TEST Empresa Beta", "TEST Empresa Alfa", "TEST Empresa Gama"]
        st = {v["empregador"]: v["status"] for v in r["vinculos"]}
        assert st == {"TEST Empresa Beta": "alerta", "TEST Empresa Alfa": "erro", "TEST Empresa Gama": "erro"}
        assert r["pendencias"] == 3 and r["nascimento"] == "01/01/1970"

    def test_remuneracoes_alfa(self):
        v = next(x for x in F.analisar(LEIT, HOJE)["vinculos"] if x["id"] == 0)
        m = {x["competencia"]: x for x in v["remuneracoes"]}
        assert len(v["remuneracoes"]) == 12 and v["remuneracoes"][0]["competencia"] == "12/2022"  # mais recente primeiro
        assert m["05/2022"]["status"] == "sem_contribuicao" and m["05/2022"]["valor"] is None
        assert m["08/2022"]["status"] == "abaixo_minimo" and m["08/2022"]["minimo"] == 1212.0
        assert m["01/2022"]["status"] == "ok"  # primeiro mês (proporcional) não marcado pelo valor
        sig = [p["sigla"] for p in v["pendencias"]]
        assert "Sem contribuição" in sig and "PREC-MENOR-MIN" in sig
        assert v["contagem"] == {"pendencia": 2, "ok": 10}

    def test_pext_e_data_fim(self):
        vs = {v["id"]: v for v in F.analisar(LEIT, HOJE)["vinculos"]}
        b = [p["sigla"] for p in vs[1]["pendencias"]]
        assert b == ["PEXT", "Data fim ausente"] and vs[1]["meses"] == 4
        g = [p["sigla"] for p in vs[2]["pendencias"]]
        assert "Data fim ausente" in g and "Sem remunerações" in g
        assert len(vs[1]["acoes"]) == len(set(vs[1]["acoes"]))  # ações sem repetir

    def test_regularizado(self):
        vs = {v["id"]: v for v in F.analisar(LEIT, HOJE, [0])["vinculos"]}
        assert vs[0]["status"] == "ok" and vs[0]["regularizado"] is True and vs[1]["regularizado"] is False

    def test_menor_min_indicador_e_sm(self):
        leit = {"vinculos": [{"empregador": "X", "inicio": "01/01/2024", "fim": "31/03/2024",
                              "remuneracoes": [{"competencia": "1/2024", "valor": 2000, "indicadores": ["PREC-MENOR-MIN"]},
                                               {"competencia": "02/2024", "valor": 2000}, {"competencia": "03/2024", "valor": 2000}]}]}
        v = F.analisar(leit, HOJE)["vinculos"][0]
        assert {x["competencia"]: x["status"] for x in v["remuneracoes"]}["01/2024"] == "abaixo_minimo"
        assert F.sm_de(1994, 6) is None and F.sm_de(2023, 4) == 1302.0 and F.sm_de(2023, 5) == 1320.0 and F.sm_de(2026, 12) == 1621.0

    def test_checklist(self):
        c = F.checklist([{"doc_id": "a", "kind": "cnis"}, {"doc_id": "b", "kind": "ppp"}], True)
        st = {x["kind"]: x["status"] for x in c["itens"]}
        assert st["cnis"] == "validado" and st["ppp"] == "enviado" and st["ctps"] == "pendente"
        assert (c["feitos"], c["total"], c["pct"]) == (2, 6, 33)
        assert F.checklist([], False)["pct"] == 0 and F.checklist([], False)["total"] == 5


def _cnis_pdf() -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    lines = ["INSS - Extrato Previdenciario - CNIS", "Nome: TEST Cliente Ficha  Data de nascimento: 15/04/1975  NIT: 123.45678.90-1", "",
             "Seq 1  NIT 123.45678.90-1  Origem do Vinculo: TEST METALURGICA ALFA LTDA  CNPJ 11.222.333/0001-81",
             "Tipo Filiado: Empregado  Data Inicio 01/02/2021  Data Fim 30/11/2021  Indicadores: (nenhum)",
             "Remuneracoes: Competencia  Remuneracao  Indicadores"]
    vals = {2: 2500.00, 3: 2500.00, 4: 2500.00, 5: 2500.00, 7: 2500.00, 8: 600.00, 9: 2500.00, 10: 2500.00, 11: 2500.00}
    for m, v in vals.items():
        lines.append(f"{m:02d}/2021   {v:.2f}" + ("   PREC-MENOR-MIN" if v < 1000 else ""))
    lines += ["", "Seq 2  Origem do Vinculo: TEST COMERCIO BETA LTDA  CNPJ 22.333.444/0001-90",
              "Tipo Filiado: Empregado  Data Inicio 01/03/2023  Data Fim 31/05/2023  Indicadores: PEXT",
              "Remuneracoes: 03/2023 3000.00   04/2023 3000.00   05/2023 3000.00", "",
              "Legenda: PEXT - Pendencia de vinculo extemporaneo; PREC-MENOR-MIN - recolhimento abaixo do minimo."]
    for ln in lines:
        c.drawString(40, y, ln)
        y -= 16
    c.save()
    return buf.getvalue()


@pytest.fixture(scope="module")
def s():
    ses = requests.Session()
    r = ses.post(f"{BASE_URL}/api/auth/login", json=OWNER, timeout=20)
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code}")
    ses.headers.update({"Authorization": f"Bearer {r.json().get('session_token') or r.json().get('token')}"})
    return ses


@pytest.fixture(scope="module")
def cli(s):
    r = s.post(f"{BASE_URL}/api/office/clients", json={"name": "TEST_Cliente Ficha iter222", "contact": "x", "situation": "novo"})
    assert r.status_code == 200, r.text
    cid = r.json()["client_id"]
    yield cid
    DB.office_client_docs.delete_many({"client_id": cid})
    DB.office_client_cnis.delete_many({"client_id": cid})
    DB.office_clients.delete_one({"client_id": cid})


def _up(s, cid, kind, data, name, ct):
    h = {"Authorization": s.headers["Authorization"]}
    return requests.post(f"{BASE_URL}/api/office/clients/{cid}/docs", headers=h, files={"file": (name, data, ct)}, data={"kind": kind}, timeout=30)


# Endpoints: ficha, documentos, leitura do CNIS e regularizado
class TestFichaApi:
    def test_ficha_vazia_e_sem_cnis(self, s, cli):
        r = s.get(f"{BASE_URL}/api/office/clients/{cli}/ficha")
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["cnis"] is None and j["checklist"]["pct"] == 0 and len(j["checklist"]["itens"]) == 8
        r = s.post(f"{BASE_URL}/api/office/clients/{cli}/cnis/ler")
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "FC-04"
        r = s.post(f"{BASE_URL}/api/office/clients/{cli}/cnis/vinculos/0/regularizado", json={"regularizado": True})
        assert r.status_code == 404

    def test_upload_validacoes(self, s, cli):
        r = _up(s, cli, "xpto", PNG, "a.png", "image/png")
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "FC-01"
        r = _up(s, cli, "rg_cpf", b"", "a.png", "image/png")
        assert r.status_code == 413 and r.json()["detail"]["codigo"] == "FC-02"
        assert s.get(f"{BASE_URL}/api/office/clients/cli_naoexiste/ficha").status_code == 404

    def test_upload_baixar_apagar(self, s, cli):
        r = _up(s, cli, "rg_cpf", PNG, "TEST_rg.png", "image/png")
        assert r.status_code == 200, r.text
        did = r.json()["doc_id"]
        ck = s.get(f"{BASE_URL}/api/office/clients/{cli}/ficha").json()["checklist"]
        it = next(x for x in ck["itens"] if x["kind"] == "rg_cpf")
        assert it["status"] == "enviado" and it["arquivos"][0]["doc_id"] == did and ck["pct"] == 20
        g = s.get(f"{BASE_URL}/api/office/clients/{cli}/docs/{did}")
        assert g.status_code == 200 and g.content == PNG and g.headers["content-type"].startswith("image/png")
        assert s.delete(f"{BASE_URL}/api/office/clients/{cli}/docs/{did}").status_code == 200
        assert s.get(f"{BASE_URL}/api/office/clients/{cli}/docs/{did}").status_code == 404
        assert s.delete(f"{BASE_URL}/api/office/clients/{cli}/docs/{did}").status_code == 404
        ck = s.get(f"{BASE_URL}/api/office/clients/{cli}/ficha").json()["checklist"]
        assert ck["pct"] == 0

    def test_ler_cnis_real(self, s, cli):
        r = _up(s, cli, "cnis", _cnis_pdf(), "TEST_cnis.pdf", "application/pdf")
        assert r.status_code == 200, r.text
        n0 = DB.motor_leituras.count_documents({"office_id": DB.office_clients.find_one({"client_id": cli})["office_id"]})
        r = s.post(f"{BASE_URL}/api/office/clients/{cli}/cnis/ler", timeout=180)
        assert r.status_code == 200, r.text
        j = r.json()
        print("CNIS lido:", [(v["empregador"], v["status"], [p["sigla"] for p in v["pendencias"]]) for v in j["cnis"]["vinculos"]])
        vs = j["cnis"]["vinculos"]
        assert len(vs) == 2 and "BETA" in vs[0]["empregador"].upper()  # mais recente primeiro
        alfa, beta = vs[1], vs[0]
        m = {x["competencia"]: x["status"] for x in alfa["remuneracoes"]}
        assert m.get("06/2021") == "sem_contribuicao" and m.get("08/2021") == "abaixo_minimo"
        assert alfa["status"] == "erro" and "PEXT" in [p["sigla"] for p in beta["pendencias"]] and beta["status"] == "alerta"
        assert next(x for x in j["checklist"]["itens"] if x["kind"] == "cnis")["status"] == "validado"
        n1 = DB.motor_leituras.count_documents({"office_id": DB.office_clients.find_one({"client_id": cli})["office_id"]})
        assert n1 == n0 + 1
        # regularizado → ok, desfazer → volta
        r = s.post(f"{BASE_URL}/api/office/clients/{cli}/cnis/vinculos/{alfa['id']}/regularizado", json={"regularizado": True})
        assert r.status_code == 200
        a2 = next(v for v in r.json()["cnis"]["vinculos"] if v["id"] == alfa["id"])
        assert a2["status"] == "ok" and a2["regularizado"] is True
        g = s.get(f"{BASE_URL}/api/office/clients/{cli}/ficha").json()
        assert next(v for v in g["cnis"]["vinculos"] if v["id"] == alfa["id"])["regularizado"] is True
        r = s.post(f"{BASE_URL}/api/office/clients/{cli}/cnis/vinculos/{alfa['id']}/regularizado", json={"regularizado": False})
        assert next(v for v in r.json()["cnis"]["vinculos"] if v["id"] == alfa["id"])["status"] == "erro"

    def test_isolamento_outro_escritorio(self, s, cli):
        email = f"test_ficha_{uuid.uuid4().hex[:8]}@example.org"
        r = requests.post(f"{BASE_URL}/api/auth/signup", json={"email": email, "password": "Senha12345!", "name": "TEST Ficha Iso", "phone": "11987654321", "accept_terms": True})
        if r.status_code != 200:
            pytest.skip(f"signup indisponível {r.status_code}")
        h = {"Authorization": f"Bearer {r.json()['session_token']}"}
        oid = None
        try:
            e = requests.post(f"{BASE_URL}/api/espacos", json={"catalogo": "escritorio", "nome": "TEST Ficha Iso Esc"}, headers=h)
            assert e.status_code == 200, e.text
            oid = e.json()["office_id"]
            assert requests.get(f"{BASE_URL}/api/office/clients/{cli}/ficha", headers=h).status_code == 404
            assert requests.post(f"{BASE_URL}/api/office/clients/{cli}/cnis/ler", headers=h).status_code == 404
            assert requests.post(f"{BASE_URL}/api/office/clients/{cli}/docs", headers=h, files={"file": ("a.png", PNG, "image/png")}, data={"kind": "rg_cpf"}).status_code == 404
            d = DB.office_client_docs.find_one({"client_id": cli, "deleted_at": None})
            if d:
                assert requests.get(f"{BASE_URL}/api/office/clients/{cli}/docs/{d['doc_id']}", headers=h).status_code == 404
                assert requests.delete(f"{BASE_URL}/api/office/clients/{cli}/docs/{d['doc_id']}", headers=h).status_code == 404
            assert requests.post(f"{BASE_URL}/api/office/clients/{cli}/cnis/vinculos/0/regularizado", headers=h, json={"regularizado": True}).status_code == 404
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
