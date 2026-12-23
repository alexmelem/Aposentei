# iter442/443: Planejamento — atrasados (math puro em planejamento.custo_atrasos + API ja_contados/futuros/422), complementação, efeito passa_a_ter, PDF, revisão/lei mudou
# Restauração: python /app/backend/tests/snap_iter443_demo_plan.py save (antes) / restore (depois)
import io
import os
import sys
from datetime import date

import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, "/app/backend")
import planejamento as P  # noqa: E402

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
DEMO_CPF, DEMO_PW = "529.982.247-25", "Revisao2026"
OFF, CASO = "of_demo_escritorio", "cs_demo_escritorio"
URL = f"{API}/casos/{CASO}/planejamento"
SAL = f"{API}/casos/{CASO}/salarios"
CENS = [{"id": "parar", "nome": "TEST_ parar", "categoria": "parar", "salario": 0},
        {"id": "minimo", "nome": "TEST_ minimo", "categoria": "individual", "salario": 0}]
HOJE = date(2026, 12, 21)  # segunda-feira
SELIC = {(2026, m): 1.0 for m in range(1, 13)} | {(2025, m): 1.0 for m in range(1, 13)}


def _smt(c):
    return P._mot.sm(c), P._mot.teto(c)


# ---------- função pura: custo_atrasos ----------
class TestCustoAtrasosPuro:
    def test_principal_clamp_minimo_teto(self):
        comps = [(2023, m) for m in range(1, 7)]
        a = P.custo_atrasos(comps, 3000, HOJE, SELIC)
        exp = round(sum(round(min(max(3000, _smt(c)[0]), _smt(c)[1]) * 0.2, 2) for c in comps), 2)
        assert a["meses"] == 6 and a["fora"] == [] and abs(a["principal"] - exp) < 0.02
        assert abs(a["custo"] - a["principal"] - a["acrescimos"]) < 0.02
        assert a["acrescimos"] >= a["principal"] * 0.21  # multa 20% + juros >= 1%
        sm, tt = _smt((2024, 3))
        assert abs(P.custo_atrasos([(2024, 3)], 0, HOJE, SELIC)["principal"] - round(sm * 0.2, 2)) < 0.01
        assert abs(P.custo_atrasos([(2024, 3)], 999999, HOJE, SELIC)["principal"] - round(tt * 0.2, 2)) < 0.01

    def test_mais_de_5_anos_fora(self):
        a = P.custo_atrasos([(2015, 1), (2015, 2), (2015, 3)], 2000, HOJE, SELIC)
        assert a["meses"] == 0 and a["fora"] == ["01/2015", "02/2015", "03/2015"] and a["custo"] == 0

    def test_pago_no_mes_do_vencimento_sem_juros(self):
        c = (2026, 11)  # vence 15/12/2026; pago em 21/12/2026 -> 6 dias de multa (0,33%/dia), sem juros
        a = P.custo_atrasos([c], 0, HOJE, SELIC)
        princ = round(_smt(c)[0] * 0.2, 2)
        dias = (HOJE - P._mot._vencimento(c)).days
        assert abs(a["acrescimos"] - round(princ * dias * 0.0033, 2)) < 0.01, a

    def test_antes_do_vencimento_sem_acrescimo(self):
        a = P.custo_atrasos([(2026, 11)], 0, date(2026, 12, 10), SELIC)
        assert a["acrescimos"] == 0 and a["meses"] == 1

    def test_juros_selic_acumulada_mais_1(self):
        c = (2026, 9)  # vence 15/10/2026; SELIC de 11/2026 + 1% no mês do pagamento (12/2026)
        a = P.custo_atrasos([c], 0, HOJE, {(2026, 11): 0.9})
        princ = round(_smt(c)[0] * 0.2, 2)
        assert abs(a["acrescimos"] - (round(princ * 0.2, 2) + round(princ * 1.9 / 100, 2))) < 0.02, a

    def test_antes_2019(self):
        a = P.custo_atrasos([(2022, 10), (2022, 11)], 0, date(2025, 1, 10), SELIC)
        assert a["antes_2019"] == 0
        assert P.custo_atrasos([(2019, 10), (2019, 11)], 0, date(2024, 6, 10), SELIC)["antes_2019"] == 1

    def test_comps_e_comparar(self):
        assert P._comps("11/2023", "02/2024") == [(2023, 11), (2023, 12), (2024, 1), (2024, 2)]
        r = P.comparar({"primeira": None}, {"primeira": {"regra": "X", "data": "01/2030", "valor": 1500, "meses_ate": 30}})
        assert r["passa_a_ter"] is True and r["antes"] is None and r["depois"]["valor"] == 1500
        r2 = P.comparar({"primeira": {"meses_ate": 10, "valor": 1000}}, {"primeira": {"meses_ate": 4, "valor": 1100}})
        assert r2["passa_a_ter"] is False and r2["adianta_meses"] == 6 and r2["ganho_mensal"] == 100


# ---------- API ----------
@pytest.fixture(scope="module")
def ctx():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": DEMO_CPF, "senha": DEMO_PW}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login demo falhou {r.status_code}")
    H = {"Authorization": f"Bearer {r.json()['session_token']}"}
    assert requests.post(f"{API}/espacos/ativo", json={"office_id": OFF}, headers=H, timeout=30).status_code == 200
    o = requests.get(URL, headers=H, timeout=120)
    assert o.status_code == 200, o.text
    s = requests.get(SAL, headers=H, timeout=60).json()
    itens = [x for x in (s.get("itens") or []) if not str(x.get("sid", "")).startswith("TEST_")]
    yield {"H": H, "orig": o.json(), "sal_itens": itens}
    requests.put(SAL, headers=H, json={"itens": itens}, timeout=120)


def _put(ctx, atraso=None, cens=None):
    return requests.put(URL, headers=ctx["H"], json={"cenarios": cens or CENS, "atraso": atraso}, timeout=180)


@pytest.fixture
def periodo_curto():
    """Encurta o período p2 do demo para terminar em 05/2026 (06 a 11/2026 ficam livres); restaura no fim."""
    from pymongo import MongoClient
    load_dotenv('/app/backend/.env')
    db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
    q = {"caso_id": CASO, "chave": f"o:{OFF}", "periodos.pid": "p2"}
    old = next(x["fim"] for x in db.casos_periodos.find_one(q)["periodos"] if x["pid"] == "p2")
    db.casos_periodos.update_one(q, {"$set": {"periodos.$.fim": "2026-05-31"}})
    yield
    db.casos_periodos.update_one(q, {"$set": {"periodos.$.fim": old}})


class TestAtrasoApi:
    def test_ja_contados(self, ctx):
        r = _put(ctx, {"de": "01/2023", "ate": "06/2023", "salario": 3000})
        assert r.status_code == 200, r.text
        a = r.json()["atraso"]
        assert a["meses"] == 0 and a["custo"] == 0 and a["ja_contados"] == [f"{m:02d}/2023" for m in range(1, 7)] and a["futuros"] == []
        g = requests.get(URL, headers=ctx["H"], timeout=120).json()
        assert g["atraso_cfg"] == {"de": "01/2023", "ate": "06/2023", "salario": 3000} and g["atraso"]["ja_contados"]

    def test_futuros(self, ctx):
        a = _put(ctx, {"de": "11/2026", "ate": "02/2027", "salario": 0}).json()["atraso"]
        print("futuros:", a["meses"], a["ja_contados"], a["futuros"], a["fora"])
        assert a["meses"] == 0 and a["ja_contados"] == ["11/2026"] and a["futuros"] == ["12/2026", "01/2027", "02/2027"] and a["fora"] == []

    def test_de_depois_de_ate_422(self, ctx):
        r = _put(ctx, {"de": "06/2024", "ate": "01/2024", "salario": 0})
        assert r.status_code == 422, r.text
        assert "antes do final" in r.text

    @pytest.mark.parametrize("bad", [{"de": "13/2023", "ate": "01/2024"}, {"de": "1/2023", "ate": "01/2024"}, {"de": "2023-01", "ate": "01/2024"}, {"de": "01/2023", "ate": "02/2023", "salario": -1}])
    def test_formato_invalido_422(self, ctx, bad):
        assert _put(ctx, bad).status_code == 422

    def test_meses_livres_com_periodo_curto(self, ctx, periodo_curto):
        a = _put(ctx, {"de": "04/2026", "ate": "08/2026", "salario": 0}).json()["atraso"]
        print("livres:", {k: a.get(k) for k in ("meses", "custo", "principal", "acrescimos", "ja_contados", "passa_a_ter", "adianta_meses", "antes", "depois")})
        assert a["ja_contados"] == ["04/2026", "05/2026"] and a["meses"] == 3
        assert abs(a["principal"] - round(sum(round(_smt((2026, m))[0] * 0.2, 2) for m in (6, 7, 8)), 2)) < 0.02
        assert a["acrescimos"] > 0 and "passa_a_ter" in a

    def test_null_limpa(self, ctx):
        d = _put(ctx, None).json()
        assert d["atraso"] is None and d["atraso_cfg"] is None


class TestComplementacaoEPdf:
    def test_sem_abaixo_null(self, ctx):
        assert requests.put(SAL, headers=ctx["H"], json={"itens": ctx["sal_itens"]}, timeout=120).status_code == 200
        assert _put(ctx, None).json()["complementacao"] is None

    def test_complementacao_com_abaixo(self, ctx):
        antes = _put(ctx, None).json()
        itens = list(ctx["sal_itens"]) + [{"sid": f"TEST_c{i}", "competencia": f"{m:02d}/2021", "valor": 500.0, "origem": "manual"} for i, m in enumerate((3, 4, 5))]
        assert requests.put(SAL, headers=ctx["H"], json={"itens": itens}, timeout=120).status_code == 200
        d = _put(ctx, {"de": "01/2023", "ate": "03/2023", "salario": 0}).json()
        c = d["complementacao"]
        print("complementacao:", c, "| tempo_hoje antes/depois:", antes["tempo_hoje"], "/", d["tempo_hoje"], "| competencias:", d["competencias"])
        assert c is not None
        sm = _smt((2021, 3))[0]
        assert c["meses"] == 3 and abs(c["diferenca"] - 3 * (sm - 500)) < 0.05
        assert abs(c["custo_75"] - round(c["diferenca"] * 0.075, 2)) < 0.02 and abs(c["custo_20"] - round(c["diferenca"] * 0.2, 2)) < 0.02
        assert c["competencias"] == ["03/2021", "04/2021", "05/2021"] and "passa_a_ter" in c
        assert d["competencias"] == 0  # meses abaixo do mínimo não entram em na_media

    def test_pdf_itens(self, ctx):
        r = requests.post(f"{URL}/relatorio-link", headers=ctx["H"], timeout=30)
        assert r.status_code == 200
        p = requests.get(f"{BASE_URL}{r.json()['url']}", timeout=180)
        assert p.status_code == 200 and p.content[:4] == b"%PDF"
        from pypdf import PdfReader
        txt = " ".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(p.content)).pages).replace("\n", " ")
        assert "Pagar contribuições em atraso" in txt and "Complementar meses abaixo do mínimo" in txt


class TestRevisao:
    def test_lei_mudou_nao_admin_403(self, ctx):
        r = requests.post(f"{API}/admin/planejamento/lei-mudou", headers=ctx["H"], json={"motivo": "TEST_ reforma"}, timeout=30)
        assert r.status_code == 403, r.status_code

    def test_lei_mudou_validacao(self):
        r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
        if r.status_code != 200:
            pytest.skip("admin login falhou")
        HA = {"Authorization": f"Bearer {r.json()['session_token']}"}
        assert requests.post(f"{API}/admin/planejamento/lei-mudou", headers=HA, json={"motivo": "abc"}, timeout=30).status_code == 422
        assert requests.post(f"{API}/admin/planejamento/lei-mudou", json={"motivo": "TEST_ reforma"}, timeout=30).status_code in (401, 403)
