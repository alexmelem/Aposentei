# iter435: relatório do Tempo/Planejamento em 5 tópicos + anexos, _doc_do_cliente (titular do documento), atrasados para ação judicial (DER)
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
_db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DEMO_CPF, DEMO_PW = "529.982.247-25", "Revisao2026"
CASO = "cs_demo_escritorio"


@pytest.fixture(scope="module")
def ctx():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": DEMO_CPF, "senha": DEMO_PW}, timeout=30)
    assert r.status_code == 200, r.text
    H = {"Authorization": f"Bearer {r.json()['session_token']}"}
    a = requests.post(f"{API}/espacos/ativo", json={"office_id": "of_demo_escritorio"}, headers=H, timeout=30)
    assert a.status_code == 200, a.text
    out = {"H": H}
    yield out
    if out.get("caso"):
        requests.delete(f"{API}/office/cases/{out['caso']}", headers=H, timeout=30)
        for col in ("casos_periodos", "casos_salarios"):
            _db[col].delete_many({"chave": "o:of_demo_escritorio", "caso_id": out["caso"]})
    if out.get("cli"):
        requests.delete(f"{API}/office/clients/{out['cli']}", headers=H, timeout=30)


def _pdf_text(ctx, path):
    r = requests.post(f"{API}/casos/{CASO}/{path}/relatorio-link", headers=ctx["H"], timeout=60)
    assert r.status_code == 200, r.text
    url = r.json()["url"]
    assert url.startswith("/api/")
    p = requests.get(f"{BASE_URL}{url}", timeout=180)
    assert p.status_code == 200, p.text[:400]
    assert p.headers["content-type"].startswith("application/pdf")
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        f.write(p.content)
    txt = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True).stdout
    os.unlink(f.name)
    return txt.upper()  # títulos das seções saem em versalete


def _ordem(txt, marcos):
    pos, last = [], -1
    for m in marcos:
        i = txt.find(m, last + 1)
        assert i > last, f"'{m}' fora de ordem/ausente (último idx {last}); trecho: {txt[:1500]}"
        pos.append(i)
        last = i
    return pos


MARCOS = ["01 • PAINEL EXECUTIVO", "02 • REGRAS DE APOSENTADORIA", "03 • TEMPO DE CONTRIBUIÇÃO USADO", "04 • MÉDIA E VALOR DO BENEFÍCIO", "05 • CONCLUSÃO E RECOMENDAÇÕES", "ANEXO 1"]


# Relatório do Tempo de contribuição (periodos)
class TestRelatorioPeriodos:
    def test_ordem_secoes(self, ctx):
        txt = _pdf_text(ctx, "periodos")
        ctx["per_txt"] = txt
        _ordem(txt, MARCOS)
        assert "PERÍODOS DE CONTRIBUIÇÃO" in txt[txt.find("ANEXO 1"):]

    def test_sem_auxilio_na_secao_02(self, ctx):
        txt = ctx.get("per_txt") or _pdf_text(ctx, "periodos")
        sec = txt[txt.find("02 • REGRAS DE APOSENTADORIA"):txt.find("03 • TEMPO DE CONTRIBUIÇÃO USADO")]
        assert not re.search(r"aux[ií]lio", sec, re.I), sec[:2000]

    def test_secao_02_inclui_transicao_e_conclusao_coerente(self, ctx):
        # demo: Pedágio 50%/100% cumpridas (GET /periodos resumo) -> devem aparecer na seção 02 e a conclusão não pode dizer "nenhuma regra"
        txt = ctx.get("per_txt") or _pdf_text(ctx, "periodos")
        sec = txt[txt.find("02 • REGRAS DE APOSENTADORIA"):txt.find("03 • TEMPO DE CONTRIBUIÇÃO USADO")]
        assert "PEDÁGIO DE 100%" in sec, "regras de transição ausentes na seção 02"
        assert "NENHUMA REGRA ESTÁ CUMPRIDA" not in txt, "conclusão contradiz o painel (melhor regra hoje = Pedágio de 100%)"

    def test_link_invalido_401(self):
        r = requests.get(f"{API}/periodos/pdf/abc.def.ghi", timeout=30)
        assert r.status_code == 401


# Relatório do Planejamento previdenciário
class TestRelatorioPlanejamento:
    def test_ordem_e_titulo(self, ctx):
        txt = _pdf_text(ctx, "planejamento")
        assert "PLANEJAMENTO PREVIDENCIÁRIO" in txt
        _ordem(txt, MARCOS)
        sec = txt[txt.find("02 • REGRAS DE APOSENTADORIA"):txt.find("03 • TEMPO DE CONTRIBUIÇÃO USADO")]
        assert not re.search(r"aux[ií]lio", sec, re.I), sec[:2000]


# Unit: o documento é do cliente?
class TestDocDoCliente:
    def test_casos(self):
        import server
        assert server._doc_do_cliente({"titular_nome": "JOSE CARLOS PEREIRA"}, "Maria da Silva", "") != ""
        assert server._doc_do_cliente({"titular_nome": "MARIA DA SILVA SOUZA"}, "Maria da Silva", "") == ""
        assert server._doc_do_cliente({"titular_cpf": "529.982.247-25", "titular_nome": "MARIA DA SILVA"}, "Maria da Silva", "11144477735") != ""
        assert server._doc_do_cliente({"titular_nome": "MARIA SOUZA"}, "Maria", "") == ""
        assert server._doc_do_cliente({"titular_cpf": "11144477735", "titular_nome": "OUTRO NOME"}, "Maria", "111.444.777-35") == ""
        assert server._doc_do_cliente({}, "Maria", "") == ""
        assert server._doc_do_cliente({"titular_nome": "MARIA SANTOS"}, "Maria da Silva", "") != ""  # só o primeiro nome bate


# Atrasados para ação judicial
class TestAtrasados:
    def test_calculo(self, ctx):
        r = requests.post(f"{API}/casos/{CASO}/atrasados", headers=ctx["H"], timeout=90,
                          json={"der": "2021-03-15", "ate": "2027-06-30", "rmi": 2000, "ajuizamento": "2026-12-01"})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["rmi"] == 2000
        assert d["total_corrigido"] > d["total_nominal"] > 0
        assert d["prescritas"] > 0
        assert any(p["tipo"] == "13º salário" for p in d["parcelas"])
        assert d["parcelas"][0]["competencia"] == "03/2021"
        assert d["parcelas"][0]["valor"] < 2000  # mês da DER proporcional
        assert d["valor_atual_mensal"] > 2000  # reajustes anuais
        assert all(p["prescrito"] for p in d["parcelas"] if p["competencia"].endswith("/2021") and int(p["competencia"][:2]) < 12)
        ctx["atr"] = d

    def test_ate_antes_der_422(self, ctx):
        r = requests.post(f"{API}/casos/{CASO}/atrasados", headers=ctx["H"], timeout=30, json={"der": "2021-03-15", "ate": "2021-03-15", "rmi": 2000})
        assert r.status_code == 422
        assert r.json()["detail"]["codigo"] == "AT-01"

    def test_sem_rmi_caso_demo(self, ctx):
        r = requests.post(f"{API}/casos/{CASO}/atrasados", headers=ctx["H"], timeout=90, json={"der": "2021-03-15", "ate": "2027-06-30"})
        assert r.status_code in (200, 422), r.text
        if r.status_code == 422:
            assert r.json()["detail"]["codigo"] == "AT-03"
        else:
            assert r.json()["rmi"] > 0
        print("sem rmi demo:", r.status_code, r.text[:200])

    def test_sem_rmi_caso_vazio_at03(self, ctx):
        cli = requests.post(f"{API}/office/clients", headers=ctx["H"], json={"name": "TEST_i435 Joao"}, timeout=30)
        assert cli.status_code == 200, cli.text
        ctx["cli"] = cli.json()["client_id"]
        cs = requests.post(f"{API}/office/cases", headers=ctx["H"], json={"client_id": ctx["cli"], "title": "TEST_i435 caso"}, timeout=30)
        assert cs.status_code == 200, cs.text
        ctx["caso"] = cs.json()["case_id"]
        r = requests.post(f"{API}/casos/{ctx['caso']}/atrasados", headers=ctx["H"], timeout=60, json={"der": "2021-03-15", "ate": "2027-06-30"})
        assert r.status_code == 422, r.text
        assert r.json()["detail"]["codigo"] == "AT-03"

    def test_sem_auth(self):
        r = requests.post(f"{API}/casos/{CASO}/atrasados", timeout=30, json={"der": "2021-03-15", "ate": "2027-06-30", "rmi": 2000})
        assert r.status_code in (401, 403)

    def test_rmi_invalido(self, ctx):
        r = requests.post(f"{API}/casos/{CASO}/atrasados", headers=ctx["H"], timeout=30, json={"der": "2021-03-15", "ate": "2027-06-30", "rmi": -5})
        assert r.status_code == 422
