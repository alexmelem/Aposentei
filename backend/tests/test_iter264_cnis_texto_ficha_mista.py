# Iter264: leitura do CNIS pelo texto (cnis_texto), análise mista (ajustes de vínculos), pasta do cliente e PDF lado a lado.
# PRIVACIDADE: o CNIS real (/tmp/real/cnis.pdf) só é lido em memória; os testes checam apenas contagens.
import os
import sys
import uuid
from datetime import date, datetime, timezone
from io import BytesIO

import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, "/app/backend")
import cnis_texto as ct  # noqa: E402
import ficha_cliente as fc  # noqa: E402
import relatorio_pdf as rp  # noqa: E402

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
REAL = "/tmp/real/cnis.pdf"

SINT = """CNIS - Cadastro Nacional de Informações Sociais   Extrato Previdenciário
NIT: 123.45678.90-1   Data de nascimento: 10/04/1968
Seq.   NIT              Código Emp.          Origem do Vínculo          Tipo Filiado    Data Início   Data Fim    Últ. Remun.   Indicadores
1      123.45678.90-1   11.222.333/0001-44   TEST EMPRESA ALFA LTDA     Empregado ou Agente Público   01/02/2010   15/03/2011                PEXT
Competência  Remuneração   Indicadores
02/2010   1.500,00        03/2010   1.600,00   PREM-EXT
04/2010   1.700,00
Seq.   NIT              Código Emp.          Origem do Vínculo          Tipo Filiado    Data Início   Data Fim    Últ. Remun.
2      123.45678.90-1   22.333.444/0001-55   TEST EMPRESA BETA SA       Empregado ou Agente Público   01/05/2012                 06/2012
Competência  Remuneração
05/2012   2.000,00
06/2012   2.100,00
Seq.   NIT              Código Emp.          Origem do Vínculo          Tipo Filiado    Data Início   Data Fim
3      123.45678.90-1                        AGRUPAMENTO DE CONTRATANTES/COOPERATIVAS   Contribuinte Individual   01/01/2015   31/03/2015
Competência  Contratante   Remuneração   Indicadores
01/2015   33.444.555/0001-66   500,00   PREM-EXT, IREM-INDPEND
01/2015   44.555.666/0001-77   700,00
02/2015   33.444.555/0001-66   900,00
"""


def _layout_real():
    if not os.path.exists(REAL):
        pytest.skip("CNIS real ausente")
    from pypdf import PdfReader
    r = PdfReader(REAL)
    return "\n".join((p.extract_text(extraction_mode="layout") or "") for p in r.pages)


# ---------------- cnis_texto com texto sintético
class TestCnisSintetico:
    def test_ler_vinculos_e_datas(self):
        c = ct.ler(SINT)
        assert c and len(c["vinculos"]) == 3
        v1, v2, v3 = c["vinculos"]
        assert (v1["inicio"], v1["fim"], v1["cnpj"]) == ("01/02/2010", "15/03/2011", "11.222.333/0001-44")
        assert "PEXT" in v1["indicadores"]
        assert v2["fim"] == "" and v2["ultima"] == "06/2012"
        assert c["nascimento"] == "10/04/1968"

    def test_remuneracoes_e_siglas(self):
        v1 = ct.ler(SINT)["vinculos"][0]
        comps = {x["competencia"]: x for x in v1["remuneracoes"]}
        assert set(comps) == {"02/2010", "03/2010", "04/2010"}
        assert comps["03/2010"]["valor"] == 1600.0 and comps["03/2010"]["indicadores"] == ["PREM-EXT"]

    def test_agrupamento_soma_por_competencia(self):
        v3 = ct.ler(SINT)["vinculos"][2]
        comps = {x["competencia"]: x for x in v3["remuneracoes"]}
        assert comps["01/2015"]["valor"] == 1200.0
        assert comps["02/2015"]["valor"] == 900.0
        assert comps["01/2015"]["indicadores"] == ["PREM-EXT", "IREM-INDPEND"]  # sem espaços sobrando
        assert v3["empregador"].startswith("Contribuinte individual")

    def test_nao_cnis(self):
        assert ct.ler("um texto qualquer") is None and ct.e_cnis("") is False

    def test_para_simulacao_soma(self):
        s = ct.para_simulacao(ct.ler(SINT))
        assert [x["competencia"] for x in s["remuneracoes"]][:2] == ["02/2010", "03/2010"]
        d = {x["competencia"]: x["valor"] for x in s["remuneracoes"]}
        assert d["01/2015"] == 1200.0 and len(s["vinculos"]) == 3 and all("ultima" in v for v in s["vinculos"])


# ---------------- cnis_texto com o CNIS real (só contagens)
class TestCnisReal:
    def test_contagens(self):
        c = ct.ler(_layout_real())
        assert len(c["vinculos"]) == 25
        n = sum(len(v["remuneracoes"]) for v in c["vinculos"])
        assert 760 <= n <= 780, n

    def test_sem_fim_com_ultima(self):
        c = ct.ler(_layout_real())
        sem_fim = [v for v in c["vinculos"] if not v["fim"]]
        assert sem_fim and all(v["ultima"] for v in sem_fim if v["remuneracoes"])

    def test_siglas_limpas(self):
        c = ct.ler(_layout_real())
        sig = {t for v in c["vinculos"] for x in v["remuneracoes"] for t in x["indicadores"]}
        assert "PREM-EXT" in sig and all(t == t.strip() and t for t in sig)

    def test_analisar_e_simulacao(self):
        c = ct.ler(_layout_real())
        a = fc.analisar(c, date(2026, 12, 1))
        assert a["tc_meses"] > 300 and a["tempo_total"] and len(a["vinculos"]) == 25
        assert len(ct.para_simulacao(c)["remuneracoes"]) > 400


# ---------------- análise mista
class TestAjustes:
    LEIT = {"vinculos": [{"empregador": "A", "inicio": "01/01/2010", "fim": "31/12/2010", "remuneracoes": []},
                         {"empregador": "B", "inicio": "01/01/2012", "fim": "31/12/2012", "remuneracoes": []}]}

    def test_editar_tirar_incluir(self):
        aj = {"editados": {"0": {"empregador": "A2", "inicio": "01/06/2010", "fim": "31/12/2010"}}, "removidos": [1],
              "incluidos": [{"empregador": "C", "inicio": "01/01/2020", "fim": "31/12/2020"}]}
        a = fc.analisar(fc.aplicar_ajustes(self.LEIT, aj), date(2026, 12, 1))
        por = {v["empregador"]: v for v in a["vinculos"]}
        assert set(por) == {"A2", "C"} and por["A2"]["origem"] == "editado" and por["C"]["origem"] == "manual"
        assert a["tc_meses"] == 7 + 12


# ---------------- PDF: comparação lado a lado
class TestPdfComparar:
    def test_secao_comparar(self):
        from pypdf import PdfReader
        r = {"titulo": "TEST_Simulação", "resumo": [{"rotulo": "x", "valor": "y"}],
             "grafico": [{"regra": "Pontos", "data": "01/03/2028", "valor": 3200.0, "percentual": 80},
                         {"regra": "Idade", "data": "já cumpre", "valor": 2500.0, "percentual": 70},
                         {"regra": "Pedágio 100%", "data": "01/05/2030", "valor": 3900.0, "percentual": 100}],
             "cumprimento": {"regra": "Pontos", "itens": []}}
        pdf = rp.gerar(r, logo_png=None, cliente="TEST_Cliente")
        txt = "\n".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages)
        assert "Compare as regras: data e valor lado a lado" in txt
        assert "MELHOR" in txt
        i = txt.find("MELHOR")
        assert "Pontos" in txt[i:i + 40]  # a regra do cumprimento é a marcada


# ---------------- API: pasta do cliente e ajustes de vínculos
@pytest.fixture(scope="module")
def ofc():
    from pymongo import MongoClient
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login escritório falhou {r.status_code}")
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {r.json()['session_token']}"
    c = s.post(f"{BASE_URL}/api/office/clients", json={"name": "TEST_Ficha264", "contact": "x", "situation": "novo"}, timeout=30)
    assert c.status_code in (200, 201), c.text[:300]
    cid = c.json()["client_id"]
    oid = db.office_clients.find_one({"client_id": cid})["office_id"]
    did = f"ocd_TEST{uuid.uuid4().hex[:8]}"
    agora = datetime.now(timezone.utc)
    db.office_client_docs.insert_one({"doc_id": did, "client_id": cid, "office_id": oid, "kind": "cnis", "filename": "TEST_cnis.pdf", "storage_path": "x",
                                      "content_type": "application/pdf", "size": 1, "created_by": "TEST", "created_at": agora, "deleted_at": None})
    yield {"s": s, "db": db, "cid": cid, "oid": oid, "did": did, "agora": agora}
    db.office_client_docs.delete_many({"client_id": cid, "office_id": oid})
    db.office_client_cnis.delete_many({"client_id": cid, "office_id": oid})
    db.office_clients.delete_one({"client_id": cid, "office_id": oid})


class TestApiFicha:
    def test_a_sem_cnis_lido_fc07(self, ofc):
        r = ofc["s"].put(f"{BASE_URL}/api/office/clients/{ofc['cid']}/cnis/vinculos", json={"vinculos": []})
        assert r.status_code == 422 and "FC-07" in r.text

    def test_b_pasta_nao_lido(self, ofc):
        r = ofc["s"].get(f"{BASE_URL}/api/office/clients/{ofc['cid']}/ficha")
        assert r.status_code == 200
        p = r.json()["pasta"]
        d = next(x for x in p if x["doc_id"] == ofc["did"])
        assert {"doc_id", "tipo", "arquivo", "origem", "enviado_em", "lido_em", "lido", "ilegivel"} <= set(d)
        assert d["lido"] is False and d["lido_em"] is None and d["arquivo"] == "TEST_cnis.pdf" and d["enviado_em"]

    def test_c_pasta_lido(self, ofc):
        leit = ct.ler(SINT)
        ofc["db"].office_client_cnis.update_one({"client_id": ofc["cid"], "office_id": ofc["oid"]},
                                                {"$set": {"client_id": ofc["cid"], "office_id": ofc["oid"], "doc_id": ofc["did"], "leitura": leit, "regularizados": [], "lido_em": ofc["agora"]}}, upsert=True)
        r = ofc["s"].get(f"{BASE_URL}/api/office/clients/{ofc['cid']}/ficha").json()
        d = next(x for x in r["pasta"] if x["doc_id"] == ofc["did"])
        assert d["lido"] is True and d["lido_em"]
        assert r["cnis"] and len(r["cnis"]["vinculos"]) == 3

    def test_d_datas_invalidas_fc08(self, ofc):
        u = f"{BASE_URL}/api/office/clients/{ofc['cid']}/cnis/vinculos"
        for v in ({"id": 0, "empregador": "X", "inicio": "32/13/2010", "fim": ""}, {"id": 0, "empregador": "X", "inicio": "01/01/2012", "fim": "01/01/2011"},
                  {"id": None, "empregador": "X", "inicio": "01/01/2012", "fim": "abc"}):
            r = ofc["s"].put(u, json={"vinculos": [v]})
            assert r.status_code == 422 and "FC-08" in r.text, (v, r.status_code, r.text[:200])

    def test_e_editar_tirar_incluir(self, ofc):
        u = f"{BASE_URL}/api/office/clients/{ofc['cid']}/cnis/vinculos"
        body = {"vinculos": [{"id": 0, "empregador": "TEST EMPRESA ALFA LTDA", "inicio": "01/03/2010", "fim": "15/03/2011", "removido": False},
                             {"id": 1, "empregador": "TEST EMPRESA BETA SA", "inicio": "01/05/2012", "fim": "", "removido": True},
                             {"id": 2, "empregador": "", "inicio": "01/01/2015", "fim": "31/03/2015", "removido": False},
                             {"id": None, "empregador": "TEST_Manual", "inicio": "01/01/2020", "fim": "31/12/2020", "removido": False}]}
        r = ofc["s"].put(u, json=body)
        assert r.status_code == 200, r.text[:300]
        vs = r.json()["cnis"]["vinculos"]
        por = {v["id"]: v for v in vs}
        assert 1 not in por  # tirado
        assert por[0]["origem"] == "editado" and por[0]["inicio"] == "2010-03-01"
        assert por[2]["origem"] == "cnis"  # sem mudança
        man = [v for v in vs if v["origem"] == "manual"]
        assert len(man) == 1 and man[0]["empregador"] == "TEST_Manual" and man[0]["meses"] == 12
        # persistiu
        g = ofc["s"].get(f"{BASE_URL}/api/office/clients/{ofc['cid']}/ficha").json()["cnis"]["vinculos"]
        assert sorted(v["origem"] for v in g) == ["cnis", "editado", "manual"]
        # leitura original intacta
        assert len(ofc["db"].office_client_cnis.find_one({"client_id": ofc["cid"]})["leitura"]["vinculos"]) == 3

    def test_f_resalvar_lista_visivel_mantem_tirado(self, ofc):
        """O editor só recebe os vínculos visíveis: salvar de novo sem mexer não pode trazer o tirado de volta."""
        u = f"{BASE_URL}/api/office/clients/{ofc['cid']}/cnis/vinculos"
        vs = ofc["s"].get(f"{BASE_URL}/api/office/clients/{ofc['cid']}/ficha").json()["cnis"]["vinculos"]
        br = lambda iso: "/".join(reversed(iso[:10].split("-"))) if iso else ""
        body = {"vinculos": [{"id": None if v["origem"] == "manual" else v["id"], "empregador": v["empregador"], "inicio": br(v["inicio"]), "fim": br(v["fim"]), "removido": False} for v in vs]}
        r = ofc["s"].put(u, json=body)
        assert r.status_code == 200
        ids = {v["id"] for v in r.json()["cnis"]["vinculos"] if v["origem"] != "manual"}
        assert 1 not in ids, "vínculo tirado voltou ao salvar de novo pela lista do editor"

    def test_g_voltar_automatico(self, ofc):
        r = ofc["s"].put(f"{BASE_URL}/api/office/clients/{ofc['cid']}/cnis/vinculos", json={"vinculos": []})
        assert r.status_code == 200
        vs = r.json()["cnis"]["vinculos"]
        assert len(vs) == 3 and all(v["origem"] == "cnis" for v in vs)

    def test_h_regularizar_vinculo_manual(self, ofc):
        """Vínculo incluído à mão aparece com pendência (sem remunerações) e botão 'Marcar como regularizado'."""
        u = f"{BASE_URL}/api/office/clients/{ofc['cid']}/cnis/vinculos"
        r = ofc["s"].put(u, json={"vinculos": [{"id": None, "empregador": "TEST_Manual2", "inicio": "01/01/2020", "fim": "31/12/2020"}]})
        assert r.status_code == 200
        man = next(v for v in r.json()["cnis"]["vinculos"] if v["origem"] == "manual")
        assert man["status"] != "ok"  # tem pendência -> UI mostra o botão
        rr = ofc["s"].post(f"{BASE_URL}/api/office/clients/{ofc['cid']}/cnis/vinculos/{man['id']}/regularizado", json={"regularizado": True})
        ofc["s"].put(u, json={"vinculos": []})
        assert rr.status_code == 200, f"regularizar vínculo manual -> {rr.status_code}"
