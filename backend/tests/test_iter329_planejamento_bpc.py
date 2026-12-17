# Iter329: Planejamento previdenciário e BPC por caso (consumidor meu-caso + caso de escritório), PDF e isolamento
import json
import os

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
ST = json.load(open("/tmp/ui_iter327.json"))


def H(k, office=False):
    h = {"Authorization": f"Bearer {ST[k]['token']}"}
    if office:
        h["X-Office-Id"] = ST[k]["office_id"]
    return h


CONS, ESC_CASE = "meu-caso", ST["esc"]["case_id"]
PER = {"modo": "periodos", "nascimento": "1968-05-10", "sexo": "M",
       "periodos": [{"pid": "p1", "inicio": "1990-01-01", "fim": "2026-11-30", "empresa": "TEST_Empresa", "tipo": "comum"}]}


# ---- Planejamento: sem dados -> falta
class TestPlanejamentoFalta:
    def test_falta_sem_dados(self):
        r = requests.get(f"{API}/casos/{CONS}/planejamento", headers=H("cons"), timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        assert set(d["falta"]) == {"data de nascimento", "sexo", "períodos de contribuição"}
        assert d["resultados"] == []
        assert len(d["cenarios_cfg"]) == 3 and d["piso"] > 0 and d["teto"] > d["piso"]

    def test_pdf_422_pl02_sem_dados(self):
        r = requests.post(f"{API}/casos/{CONS}/planejamento/relatorio-link", headers=H("cons"), timeout=30)
        assert r.status_code == 200
        p = requests.get(f"{API.rsplit('/api', 1)[0]}{r.json()['url']}", timeout=60)
        assert p.status_code == 422 and p.json()["detail"]["codigo"] == "PL-02"


# ---- Planejamento: com dados -> resultados por cenário
class TestPlanejamentoComDados:
    @pytest.fixture(scope="class", autouse=True)
    def per(self):
        for k, c, o in (("cons", CONS, False), ("esc", ESC_CASE, True)):
            r = requests.put(f"{API}/casos/{c}/periodos", headers=H(k, o), json=PER, timeout=60)
            assert r.status_code == 200, r.text

    @pytest.mark.parametrize("k,c,o", [("cons", CONS, False), ("esc", ESC_CASE, True)])
    def test_resultados(self, k, c, o):
        r = requests.get(f"{API}/casos/{c}/planejamento", headers=H(k, o), timeout=90)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["falta"] == [] and len(d["resultados"]) == 3
        for res in d["resultados"]:
            assert res["regras"], res["nome"]
            for g in res["regras"]:
                assert g["data"] == "já cumpre" or (len(g["data"]) == 7 and g["data"][2] == "/")
                assert "custo_ate" in g and "valor" in g
            assert res["primeira"] is not None and res["maior"] is not None
        parar, teto = d["resultados"][0], d["resultados"][2]
        assert parar["mensal"] == 0 and all(g["custo_ate"] == 0 for g in parar["regras"])
        assert teto["mensal"] == round(d["teto"] * 0.2, 2)
        assert any(g["custo_ate"] > 0 for g in teto["regras"])
        print(c, [(x["nome"], x["primeira"]["data"], x["primeira"]["valor"], x["maior"]["valor"], x["maior"]["data"]) for x in d["resultados"]])

    def test_put_pl01_categoria(self):
        r = requests.put(f"{API}/casos/{CONS}/planejamento", headers=H("cons"), json={"cenarios": [{"id": "a", "nome": "x", "categoria": "bogus", "salario": 1}]}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PL-01"

    def test_put_pl01_id_repetido(self):
        r = requests.put(f"{API}/casos/{CONS}/planejamento", headers=H("cons"),
                         json={"cenarios": [{"id": "a", "categoria": "mei"}, {"id": "a", "categoria": "parar"}]}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PL-01"

    def test_put_max6(self):
        cs = [{"id": f"c{i}", "categoria": "individual", "salario": 2000} for i in range(7)]
        r = requests.put(f"{API}/casos/{CONS}/planejamento", headers=H("cons"), json={"cenarios": cs}, timeout=30)
        assert r.status_code == 422

    def test_put_persist_e_mei(self):
        cs = [{"id": "c1", "nome": "TEST_MEI", "categoria": "mei", "salario": 0}, {"id": "c2", "nome": "TEST_Emp", "categoria": "empregado", "salario": 5000},
              {"id": "c3", "nome": "TEST_Simp", "categoria": "simplificado"}, {"id": "c4", "nome": "TEST_BR", "categoria": "baixa_renda"},
              {"id": "c5", "nome": "TEST_Ind", "categoria": "individual", "salario": 99999}, {"id": "c6", "nome": "TEST_Par", "categoria": "parar"}]
        r = requests.put(f"{API}/casos/{CONS}/planejamento", headers=H("cons"), json={"cenarios": cs}, timeout=90)
        assert r.status_code == 200, r.text
        g = requests.get(f"{API}/casos/{CONS}/planejamento", headers=H("cons"), timeout=90).json()
        assert [x["nome"] for x in g["cenarios_cfg"]] == [c["nome"] for c in cs]
        res = {x["id"]: x for x in g["resultados"]}
        assert res["c1"]["mensal"] == round(g["piso"] * 0.05, 2)
        assert res["c5"]["base"] == g["teto"]  # limitado ao teto
        assert 0 < res["c2"]["mensal"] < 5000 * 0.15

    def test_pdf_200(self):
        r = requests.post(f"{API}/casos/{ESC_CASE}/planejamento/relatorio-link", headers=H("esc", True), timeout=30)
        p = requests.get(f"{API.rsplit('/api', 1)[0]}{r.json()['url']}", timeout=90)
        assert p.status_code == 200 and p.content[:4] == b"%PDF"

    def test_pdf_ticket_invalido(self):
        p = requests.get(f"{API}/planejamento/pdf/xxx", timeout=30)
        assert p.status_code == 401


# ---- BPC por caso
class TestBpc:
    def test_get_inicial(self):
        r = requests.get(f"{API}/casos/{CONS}/bpc", headers=H("cons"), timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        ids = [x["id"] for x in d["avaliacao"]["requisitos"]]
        assert ids[1:] == ["renda", "cadunico", "gastos"]
        print("inicial", ids, d["dados"].get("condicao"))

    def test_idoso_ok(self):
        b = {"nascimento": "1955-01-01", "condicao": "idoso", "cadunico": {"inscrito": True, "atualizado_em": "2026-06-01"},
             "familia": {"own_income": 0, "members": [{"name": "TEST_Esposa", "relation": "conjuge", "civil": "casado", "income": 300}]}}
        r = requests.put(f"{API}/casos/{CONS}/bpc", headers=H("cons"), json=b, timeout=30)
        assert r.status_code == 200, r.text
        rq = {x["id"]: x["status"] for x in r.json()["avaliacao"]["requisitos"]}
        assert rq == {"idade": "ok", "renda": "ok", "cadunico": "ok", "gastos": "informar"}, rq
        g = requests.get(f"{API}/casos/{CONS}/bpc", headers=H("cons"), timeout=30).json()
        assert g["familia_in"]["members"][0]["name"] == "TEST_Esposa"

    def test_renda_atencao_gastos_e_cadunico_velho(self):
        sm = requests.get(f"{API}/casos/{CONS}/bpc", headers=H("cons"), timeout=30).json()["familia"]["salario_minimo"]
        inc = round(sm * 0.4 * 2, 2)  # 0,4 SM por pessoa (2 pessoas)
        b = {"nascimento": "1990-01-01", "condicao": "deficiencia", "deficiencia": {"longo_prazo": True, "laudos": False, "descricao": "TEST_def"},
             "cadunico": {"inscrito": True, "atualizado_em": "2023-01-01"},
             "gastos": [{"categoria": "remedio", "valor": round(sm * 0.4, 2), "sus": False}, {"categoria": "transporte", "valor": 100}],
             "moradia": {"tipo": "TEST_casa", "comodos": 2, "sem_saneamento": True},
             "familia": {"own_income": inc, "members": [{"name": "TEST_Mae", "relation": "pai_mae", "civil": "viuvo", "income": 0}]}}
        r = requests.put(f"{API}/casos/{ESC_CASE}/bpc", headers=H("esc", True), json=b, timeout=30)
        assert r.status_code == 200, r.text
        av = r.json()["avaliacao"]
        rq = {x["id"]: x["status"] for x in av["requisitos"]}
        assert rq == {"deficiencia": "atencao", "renda": "atencao", "cadunico": "atencao", "gastos": "ok"}, rq
        assert av["renda"]["gastos_dedutiveis"] == round(sm * 0.4, 2)
        assert any("Laudos" in x for x in av["documentos"]) and "TEST_casa" in av["relatorio_social"]

    def test_renda_acima_meio_falta(self):
        b = {"condicao": "idoso", "nascimento": "1950-01-01", "familia": {"own_income": 5000, "members": []}}
        r = requests.put(f"{API}/casos/{CONS}/bpc", headers=H("cons"), json=b, timeout=30)
        rq = {x["id"]: x["status"] for x in r.json()["avaliacao"]["requisitos"]}
        assert rq["renda"] == "falta" and rq["cadunico"] == "falta"

    def test_bp02_membro(self):
        for m in ({"name": " ", "relation": "conjuge", "civil": "casado"}, {"name": "x", "relation": "bogus", "civil": "casado"}, {"name": "x", "relation": "filho", "civil": ""}):
            r = requests.put(f"{API}/casos/{CONS}/bpc", headers=H("cons"), json={"familia": {"members": [m]}}, timeout=30)
            assert r.status_code == 422 and r.json()["detail"]["codigo"] == "BP-02", m

    def test_bp01_gasto(self):
        r = requests.put(f"{API}/casos/{CONS}/bpc", headers=H("cons"), json={"gastos": [{"categoria": "bogus", "valor": 1}]}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "BP-01"

    def test_pdf_200(self):
        for k, c, o in (("cons", CONS, False), ("esc", ESC_CASE, True)):
            r = requests.post(f"{API}/casos/{c}/bpc/relatorio-link", headers=H(k, o), timeout=30)
            p = requests.get(f"{API.rsplit('/api', 1)[0]}{r.json()['url']}", timeout=60)
            assert p.status_code == 200 and p.content[:4] == b"%PDF"


# ---- Isolamento
class TestIsolamento:
    @pytest.mark.parametrize("path", ["planejamento", "bpc"])
    def test_outro_escritorio_404(self, path):
        r = requests.get(f"{API}/casos/{ESC_CASE}/{path}", headers=H("cont", True), timeout=30)
        assert r.status_code == 404
        r = requests.get(f"{API}/casos/{ESC_CASE}/{path}", headers=H("cons"), timeout=30)
        assert r.status_code == 404
        r = requests.post(f"{API}/casos/{ESC_CASE}/{path}/relatorio-link", headers=H("cont", True), timeout=30)
        assert r.status_code == 404

    def test_sem_auth_401(self):
        assert requests.get(f"{API}/casos/{CONS}/bpc", timeout=30).status_code == 401

    def test_meu_caso_isolado(self):
        d = requests.get(f"{API}/casos/meu-caso/bpc", headers=H("esc"), timeout=30).json()
        assert not (d["familia_in"].get("members") or [])


# ---- RETEST iter328 HIGH: painel do caso do escritório marca rg_cpf e laudos como enviados
class TestPainelDocsEscritorio:
    def test_rg_cpf_e_laudos(self):
        h = H("esc", True)
        cid = ST["esc"]["client_id"]
        pdf = open("/tmp/real/ppp.pdf", "rb").read()
        for kind in ("rg_cpf", "laudos"):
            r = requests.post(f"{API}/office/clients/{cid}/docs", headers=h, files={"file": (f"TEST_{kind}.pdf", pdf, "application/pdf")}, data={"kind": kind}, timeout=60)
            assert r.status_code in (200, 201), r.text
        p = requests.get(f"{API}/casos/{ESC_CASE}/painel", headers=h, timeout=90)
        assert p.status_code == 200, p.text
        chk = {x["documento"]: x["enviado"] for x in p.json()["pedido"]["checklist"]} if "checklist" in p.json()["pedido"] else None
        print(p.json()["pedido"].keys(), chk)
        assert chk and chk.get("Documento com foto e CPF") is True
