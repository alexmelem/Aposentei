# iter436: RMI na DER (sem rmi), piso do mínimo por ano, PDF dos atrasados, pré-conferência do titular (sem gastar crédito) em tempo-docs e CNIS
import hashlib
import io
import os
import subprocess
import tempfile
from pathlib import Path
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
_db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

DEMO_CPF, DEMO_PW = "529.982.247-25", "Revisao2026"
OFF = "of_demo_escritorio"
CASO = "cs_demo_escritorio"
CLI_NOME, CLI_CPF = "TEST_ Joana Pereira Lima", "11144477735"


def _pdf_outro(tag: str, nome="Carlos Alberto Souza Ribeiro", cpf="529.982.247-25", titulo="PERFIL PROFISSIOGRAFICO PREVIDENCIARIO - PPP") -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for ln in [titulo, f"Trabalhador: {nome}", f"CPF: {cpf}", "Empresa: Metalurgica Exemplo Ltda CNPJ 11.222.333/0001-81",
               "Periodo: 01/02/2001 a 30/06/2010 - Funcao: soldador - Setor: caldeiraria",
               "Agente nocivo: ruido 92 dB(A) - tecnica NHO-01 - EPI eficaz: nao",
               "Responsavel pelos registros ambientais: Eng. Fulano de Tal CREA 12345", f"Ref {tag}"] * 2:
        c.drawString(40, y, ln)
        y -= 18
    c.save()
    return buf.getvalue()


@pytest.fixture(scope="module")
def ctx():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": DEMO_CPF, "senha": DEMO_PW}, timeout=30)
    assert r.status_code == 200, r.text
    H = {"Authorization": f"Bearer {r.json()['session_token']}"}
    a = requests.post(f"{API}/espacos/ativo", json={"office_id": OFF}, headers=H, timeout=30)
    assert a.status_code == 200, a.text
    out = {"H": H, "docs": []}
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": CLI_NOME}, timeout=30)
    assert cli.status_code in (200, 201), cli.text
    out["cli"] = cli.json()["client_id"]
    _db.office_clients.update_one({"client_id": out["cli"]}, {"$set": {"cpf": CLI_CPF}})
    cs = requests.post(f"{API}/office/cases", headers=H, json={"client_id": out["cli"], "title": "TEST_i436 caso"}, timeout=30)
    assert cs.status_code in (200, 201), cs.text
    out["caso"] = cs.json()["case_id"]
    t0 = datetime.now(timezone.utc).replace(tzinfo=None)  # caso demo: apaga só o cálculo gravado durante este teste (seguro com xdist)
    yield out
    _db.atrasados_calc.delete_many({"chave": f"o:{OFF}", "caso_id": CASO, "at": {"$gte": t0}})
    _db.atrasados_calc.delete_many({"chave": f"o:{OFF}", "caso_id": out["caso"]})
    requests.delete(f"{API}/office/cases/{out['caso']}", headers=H, timeout=30)
    for col in ("casos_periodos", "casos_salarios"):
        _db[col].delete_many({"chave": f"o:{OFF}", "caso_id": out["caso"]})
    for d in out["docs"]:
        _db.office_client_docs.delete_one({"doc_id": d, "client_id": out["cli"]})
        _db.consumos.delete_many({"office_id": OFF, "key": f"leitura:{hashlib.sha256(d.encode()).hexdigest()[:24]}"})
    _db.office_client_cnis.delete_many({"client_id": out["cli"]})
    requests.delete(f"{API}/office/clients/{out['cli']}", headers=H, timeout=30)


def _atr(ctx, body, caso=CASO):
    return requests.post(f"{API}/casos/{caso}/atrasados", headers=ctx["H"], json=body, timeout=120)


# RMI na DER e piso do mínimo
class TestAtrasadosRmi:
    def test_rmi_abaixo_minimo_piso(self, ctx):
        r = _atr(ctx, {"der": "2016-03-10", "ate": "2020-12-31", "rmi": 800})
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["rmi"] == 880.0 and j["rmi_piso"] is True and j["rmi_informada"] is True and j["rmi_origem"] is None
        ev = j["evolucao"]
        assert [a["ano"] for a in ev][:1] == [2016] and {a["ano"] for a in ev} >= {2016, 2017, 2018, 2019, 2020}
        for a in ev:
            assert set(a) >= {"ano", "desde", "reajustado", "minimo", "valor", "piso"}
            assert a["valor"] == max(a["reajustado"], a["minimo"]) and a["piso"] == (a["minimo"] > a["reajustado"])
        assert any(a["minimo"] == 1045.0 for a in ev if a["ano"] == 2020)

    def test_rmi_calculada_na_der(self, ctx):
        r = _atr(ctx, {"der": "2024-03-10", "ate": "2025-06-30"})
        assert r.status_code == 200, r.text
        o = r.json()["rmi_origem"]
        assert o and set(o) >= {"regra", "valor", "fundamento", "media", "coeficiente"}
        assert o["valor"] > 0 and r.json()["rmi"] >= 1412.0 and r.json()["rmi_informada"] is False
        print("RMI origem:", o["regra"], o["valor"], o.get("coeficiente"), o.get("media"))

    def test_sem_regra_na_der_422_at03(self, ctx):
        r = _atr(ctx, {"der": "2024-03-10", "ate": "2025-06-30"}, caso=ctx["caso"])
        assert r.status_code == 422, r.text
        d = r.json()["detail"]
        assert d["codigo"] == "AT-03" and "10/03/2024" in d["texto"]

    def test_ate_antes_der_at01(self, ctx):
        r = _atr(ctx, {"der": "2024-03-10", "ate": "2024-03-01", "rmi": 2000})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "AT-01"

    def test_sem_login_401(self):
        r = requests.post(f"{API}/casos/{CASO}/atrasados", json={"der": "2024-03-10", "ate": "2025-01-01", "rmi": 2000}, timeout=30)
        assert r.status_code == 401


# Totais: parcelas, 13º proporcional, mês final proporcional, prescrição
class TestAtrasadosTotais:
    def test_totais_curto(self, ctx):
        r = _atr(ctx, {"der": "2023-05-15", "ate": "2023-08-20", "rmi": 2000})
        assert r.status_code == 200, r.text
        j = r.json()
        esperado = 2000 * (17 / 31 + 1 + 1 + 20 / 31) + 2000 * 4 / 12
        assert abs(j["total_nominal"] - esperado) < 0.05, (j["total_nominal"], esperado)
        tipos = [(x["competencia"], x["tipo"]) for x in j["parcelas"]]
        assert tipos == [("05/2023", "Benefício"), ("06/2023", "Benefício"), ("07/2023", "Benefício"), ("08/2023", "Benefício"), ("08/2023", "13º salário")]
        assert j["total_corrigido"] >= j["total_nominal"]

    def test_prescricao(self, ctx):
        r = _atr(ctx, {"der": "2015-01-10", "ate": "2022-12-31", "rmi": 3000, "ajuizamento": "2022-06-01"})
        assert r.status_code == 200, r.text
        j = r.json()
        # antes de 06/2017: 29 meses (01/2015..05/2017) + 13º de 2015 e 2016
        assert j["prescritas"] == 31, j["prescritas"]
        soma = sum(x["valor"] for x in j["parcelas"] if not x["prescrito"])
        assert abs(soma - j["total_nominal"]) < 1.0

    def test_reajuste_proporcional_1o_ano(self, ctx):
        # Portaria Interministerial MPS/MF 6/2025: DIB em 02/2024 -> reajuste de 4,17% em 01/2025 (INPC de fev a dez, incluindo o mês da DIB)
        r = _atr(ctx, {"der": "2024-02-10", "ate": "2025-03-31", "rmi": 3000})
        assert r.status_code == 200, r.text
        a25 = next(a for a in r.json()["evolucao"] if a["ano"] == 2025)
        assert abs(a25["reajustado"] - 3125.10) < 1.5, f"reajustado 2025 = {a25['reajustado']} (esperado ~3125,10 = 3000 x 1,0417)"


# PDF dos atrasados
class TestAtrasadosPdf:
    def test_pdf(self, ctx):
        body = {"der": "2016-03-10", "ate": "2020-12-31", "rmi": 800, "ajuizamento": "2020-06-01"}
        r = requests.post(f"{API}/casos/{CASO}/atrasados/relatorio-link", headers=ctx["H"], json=body, timeout=120)
        assert r.status_code == 200, r.text
        url = r.json()["url"]
        assert url.startswith("/api/atrasados/pdf/")
        p = requests.get(f"{BASE_URL}{url}", timeout=180)
        assert p.status_code == 200 and p.headers["content-type"].startswith("application/pdf"), p.text[:300]
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(p.content)
        txt = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True).stdout.upper()
        os.unlink(f.name)
        for m in ["PAINEL", "PARÂMETROS", "EVOLUÇÃO DA RENDA", "PARCELAS MÊS A MÊS", "TOTAL", "CONCLUSÃO", "SITUAÇÃO", "DEVIDA", "880,00"]:
            assert m in txt, f"'{m}' ausente no PDF"

    def test_link_erro_dados(self, ctx):
        r = requests.post(f"{API}/casos/{CASO}/atrasados/relatorio-link", headers=ctx["H"], json={"der": "2024-03-10", "ate": "2024-01-01", "rmi": 1}, timeout=60)
        assert r.status_code == 422

    def test_ticket_invalido_401(self):
        p = requests.get(f"{API}/atrasados/pdf/abc.def.ghi", timeout=30)
        assert p.status_code == 401 and p.json()["detail"]["codigo"] == "AT-05"


def _upload(ctx, kind, content, name):
    r = requests.post(f"{API}/office/clients/{ctx['cli']}/docs", headers=ctx["H"], files={"file": (name, content, "application/pdf")}, data={"kind": kind}, timeout=60)
    assert r.status_code in (200, 201), r.text
    d = r.json()["doc_id"]
    ctx["docs"].append(d)
    return d


def _consumo(doc_id):
    return _db.consumos.count_documents({"office_id": OFF, "key": f"leitura:{hashlib.sha256(doc_id.encode()).hexdigest()[:24]}"})


# Conferir antes de ler: tempo-docs e CNIS de outra pessoa
class TestPreTitular:
    def test_tempo_doc_outro_sem_custo(self, ctx):
        d = _upload(ctx, "ppp", _pdf_outro("ppp1"), "TEST_ppp_outro.pdf")
        antes = _db.consumos.count_documents({"office_id": OFF})
        r = requests.post(f"{API}/casos/{ctx['caso']}/tempo-docs/{d}/ler", headers=ctx["H"], timeout=120)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j.get("outro_titular") is True and j.get("sem_custo") is True and j["mudancas"] == []
        assert "CPF" in j["nao_recomendado"] and "nenhum crédito" in j["resumo"]
        assert _db.consumos.count_documents({"office_id": OFF}) == antes and _consumo(d) == 0
        doc = _db.office_client_docs.find_one({"doc_id": d}, {"_id": 0})
        assert not doc.get("leitura_tempo"), "não deveria ter lido com IA"
        ctx["ppp"] = d

    def test_tempo_doc_nome_ausente(self, ctx):
        d = _upload(ctx, "ppp", _pdf_outro("ppp2", cpf="sem cpf informado"), "TEST_ppp_nome.pdf")
        r = requests.post(f"{API}/casos/{ctx['caso']}/tempo-docs/{d}/ler", headers=ctx["H"], timeout=120)
        assert r.status_code == 200 and r.json().get("outro_titular") is True and "nome" in r.json()["nao_recomendado"], r.text

    def test_tempo_doc_forcar_le_e_cobra(self, ctx):
        d = ctx.get("ppp") or pytest.skip("sem doc")
        r = requests.post(f"{API}/casos/{ctx['caso']}/tempo-docs/{d}/ler?forcar=true", headers=ctx["H"], timeout=240)
        assert r.status_code == 200, r.text
        assert not r.json().get("outro_titular")
        doc = _db.office_client_docs.find_one({"doc_id": d}, {"_id": 0})
        assert doc.get("leitura_tempo"), "forcar deveria ler com IA"
        print("consumo do doc após forcar:", _consumo(d))
        assert _consumo(d) == 1

    def test_cobranca_pendente_pos_leitura(self, ctx):
        # simula leitura de PDF-foto já feita (titular diferente visto só depois da IA): não cobra; com forcar cobra uma vez
        d = _upload(ctx, "ppp", _pdf_outro("ppp3", nome=CLI_NOME, cpf="111.444.777-35"), "TEST_ppp_pend.pdf")
        _db.office_client_docs.update_one({"doc_id": d}, {"$set": {"leitura_tempo": {"titular_nome": "Outro Fulano de Tal", "titular_cpf": "52998224725", "periodos": []}, "cobranca_pendente": True}})
        r = requests.post(f"{API}/casos/{ctx['caso']}/tempo-docs/{d}/ler", headers=ctx["H"], timeout=120)
        assert r.status_code == 200 and r.json().get("outro_titular") is True and r.json().get("sem_custo") is True, r.text
        assert _consumo(d) == 0 and _db.office_client_docs.find_one({"doc_id": d})["cobranca_pendente"] is True
        r = requests.post(f"{API}/casos/{ctx['caso']}/tempo-docs/{d}/ler?forcar=true", headers=ctx["H"], timeout=120)
        assert r.status_code == 200 and not r.json().get("outro_titular"), r.text
        assert _consumo(d) == 1 and "cobranca_pendente" not in _db.office_client_docs.find_one({"doc_id": d})

    def test_cnis_outro_409(self, ctx):
        d = _upload(ctx, "cnis", _pdf_outro("cnis1", titulo="CADASTRO NACIONAL DE INFORMACOES SOCIAIS - CNIS EXTRATO PREVIDENCIARIO"), "TEST_cnis_outro.pdf")
        r = requests.post(f"{API}/office/clients/{ctx['cli']}/cnis/ler", headers=ctx["H"], timeout=120)
        assert r.status_code == 409, r.text
        assert r.json()["detail"]["codigo"] == "FC-20" and "nenhum crédito" in r.json()["detail"]["texto"]
        assert _db.office_client_cnis.count_documents({"client_id": ctx["cli"]}) == 0 and _consumo(d) == 0
        ctx["cnis"] = d

    def test_cnis_forcar_passa_conferencia(self, ctx):
        ctx.get("cnis") or pytest.skip("sem doc")
        r = requests.post(f"{API}/office/clients/{ctx['cli']}/cnis/ler?forcar=true", headers=ctx["H"], timeout=240)
        assert r.status_code != 409, r.text  # PDF falso: leitura pode dar FC-05 (sem vínculos), mas não barra pelo titular
        print("forcar CNIS:", r.status_code, r.text[:120])
        assert (_db.office_clients.find_one({"client_id": ctx["cli"]}) or {}).get("cpf") == CLI_CPF

    def test_caso_documentos_cnis_aviso(self, ctx):
        pdf = _pdf_outro("cnis2", titulo="CADASTRO NACIONAL DE INFORMACOES SOCIAIS - CNIS")
        r = requests.post(f"{API}/casos/{ctx['caso']}/documentos", headers=ctx["H"], files={"file": ("TEST_cnis2.pdf", pdf, "application/pdf")}, data={"kind": "cnis"}, timeout=120)
        assert r.status_code == 200, r.text
        j = r.json()
        ctx["docs"].append(j["doc_id"])
        assert j["lido"] is False and j.get("aviso", "").startswith("CNIS: "), j
