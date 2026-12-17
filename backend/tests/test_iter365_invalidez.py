# Iter365: Aposentadoria por incapacidade permanente (invalidez) — regra em Tempo (carência, qualidade de segurado, laudo),
# valor na Média (60%+2%/ano ou 100% acidente; +25% ajuda de terceiro) e leitura do laudo (incapacidade). Leituras plantadas, sem IA. Usa /tmp/iter336.json.
from datetime import date, timedelta

import requests

from test_iter363_tempo_historico import API, H, MADE, OID, _caso, _desf, _get, _per, _up, db, limpeza  # noqa: F401

REGRA = "Aposentadoria por incapacidade permanente (invalidez)"


def _novo(nome, ini, fim, sexo="M"):
    _, cid = _caso(f"Inv {nome}")
    p = _per([{"pid": "v1", "inicio": ini, "fim": fim, "empresa": "TEST Inval Ltda", "tipo": "comum"}])
    p["sexo"] = sexo
    r = requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json=p)
    assert r.status_code == 200, r.text
    return cid


def _inc(cid, **kw):
    body = {"total_permanente": True, "inicio": "", "acidente_trabalho": False, "doenca_grave": False, "ajuda_terceiro": False, "desempregado": False, **kw}
    return requests.put(f"{API}/casos/{cid}/periodos/incapacidade", headers=H, timeout=30, json=body)


def _regra(d):
    rs = [x for x in d["resumo"]["regras"] if x["regra"] == REGRA]
    assert len(rs) == 1, [x["regra"] for x in d["resumo"]["regras"]]
    assert rs[0]["invalidez"] is True
    return rs[0]


def _ben(cid):
    r = requests.get(f"{API}/casos/{cid}/salarios", headers=H, timeout=60)
    assert r.status_code == 200, r.text
    its = [x for x in r.json()["beneficios"]["itens"] if x["regra"] == REGRA]
    assert len(its) == 1, [x["regra"] for x in r.json()["beneficios"]["itens"]]
    return its[0]


def _lote(cid, de, ate, valor=3000):
    r = requests.post(f"{API}/casos/{cid}/salarios/lote", headers=H, timeout=60, json={"de": de, "ate": ate, "valor": valor})
    assert r.status_code == 200, r.text


# Regra no GET /periodos
class TestRegraTempo:
    def test_sem_incapacidade(self):
        cid = _novo("sem", "2000-01-01", "2010-12-31")
        d = _get(cid)
        assert d["incapacidade"] == {}
        g = _regra(d)
        assert g["cumpre"] is False and "laudo de incapacidade total e permanente" in g["falta"]

    def test_cumpre(self):
        cid = _novo("ok", "2000-01-01", "2010-12-31")
        r = _inc(cid, inicio="2011-06-01")
        assert r.status_code == 200, r.text
        assert r.json()["incapacidade"]["total_permanente"] is True and r.json()["incapacidade"]["origem"] == "manual"
        g = _regra(_get(cid))
        assert g["cumpre"] is True, g
        assert g["falta"] == ""

    def test_dii_futura_422(self):
        cid = _novo("fut", "2000-01-01", "2010-12-31")
        r = _inc(cid, inicio=(date.today() + timedelta(days=5)).isoformat())
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "TI-01", r.text
        assert _get(cid)["incapacidade"] == {}

    def test_dii_formato_invalido_422(self):
        cid = _novo("fmt", "2000-01-01", "2010-12-31")
        assert _inc(cid, inicio="10/09/2025").status_code == 422

    def test_carencia_e_doenca_grave(self):
        cid = _novo("car", "2020-01-01", "2020-06-30")
        _inc(cid, inicio="2020-08-01")
        g = _regra(_get(cid))
        assert g["cumpre"] is False and "6 contribuição(ões) de carência" in g["falta"], g
        _inc(cid, inicio="2020-08-01", doenca_grave=True)
        g = _regra(_get(cid))
        assert g["cumpre"] is True, g
        _inc(cid, inicio="2020-08-01", acidente_trabalho=True)
        assert _regra(_get(cid))["cumpre"] is True

    def test_qualidade_limites(self):
        cid = _novo("qual", "2000-01-01", "2005-12-31")  # 72 contribuições -> graça 12 (+1)
        _inc(cid, inicio="2007-01-15")  # 13 meses
        assert _regra(_get(cid))["cumpre"] is True
        _inc(cid, inicio="2007-02-15")  # 14 meses
        g = _regra(_get(cid))
        assert g["cumpre"] is False and "qualidade de segurado" in g["falta"], g
        _inc(cid, inicio="2007-06-01")
        assert _regra(_get(cid))["cumpre"] is False
        _inc(cid, inicio="2007-06-01", desempregado=True)  # graça 24
        assert _regra(_get(cid))["cumpre"] is True

    def test_mais_120_contrib(self):
        cid = _novo("120", "2000-01-01", "2010-12-31")  # 132 contribuições -> graça 24
        _inc(cid, inicio="2013-01-10")  # 25 meses
        assert _regra(_get(cid))["cumpre"] is True
        _inc(cid, inicio="2013-02-10")  # 26 meses
        assert _regra(_get(cid))["cumpre"] is False

    def test_sem_auth(self):
        cid = _novo("auth", "2000-01-01", "2010-12-31")
        r = requests.put(f"{API}/casos/{cid}/periodos/incapacidade", timeout=30, json={"total_permanente": True})
        assert r.status_code in (401, 403)


# Valor na Média e rendimentos
class TestValor:
    def test_valor_m_f_acidente_25(self):
        cid = _novo("valM", "2000-01-01", "2021-06-30", "M")  # 21 anos
        _lote(cid, "01/2000", "06/2021")
        _inc(cid, inicio="2021-08-01")
        b = _ben(cid)
        assert b["cumpre"] is True and b["coeficiente"] == 62.0, b
        assert abs(b["valor"] - round(b["media"] * 0.62, 2)) < 0.02, b
        assert "acrescimo_25" not in b
        _inc(cid, inicio="2021-08-01", acidente_trabalho=True)
        b = _ben(cid)
        assert b["coeficiente"] == 100.0 and abs(b["valor"] - b["media"]) < 0.02, b
        _inc(cid, inicio="2021-08-01", ajuda_terceiro=True)
        b = _ben(cid)
        base = round(b["media"] * 0.62, 2)
        assert abs(b["valor_sem_acrescimo"] - base) < 0.02 and abs(b["valor"] - round(base * 1.25, 2)) < 0.02, b
        assert abs(b["acrescimo_25"] - round(base * 0.25, 2)) < 0.02, b

    def test_valor_f(self):
        cid = _novo("valF", "2000-01-01", "2021-06-30", "F")
        _lote(cid, "01/2000", "06/2021")
        _inc(cid, inicio="2021-08-01")
        b = _ben(cid)
        assert b["coeficiente"] == 72.0, b


# Laudo lido preenche a incapacidade; histórico; desfazer devolve a anterior
class TestLaudo:
    def test_laudo_incapacidade(self):
        cid = _novo("laudo", "2000-01-01", "2026-06-30")
        _inc(cid, total_permanente=False, inicio="2020-01-01", desempregado=True)
        antes = _get(cid)["incapacidade"]
        did = _up(cid, "laudo", {"deficiencia": False, "incapacidade": {"total_permanente": True, "inicio": "10/09/2025", "ajuda_terceiro": True}})
        r = requests.post(f"{API}/casos/{cid}/tempo-docs/{did}/ler", headers=H, timeout=60)
        assert r.status_code == 200, r.text
        j = r.json()
        inc = j["periodos"]["incapacidade"]
        assert inc["origem"] == "laudo" and inc["total_permanente"] is True and inc["inicio"] == "2025-09-10" and inc["ajuda_terceiro"] is True, inc
        hs = [h for h in j["periodos"]["historico"] if "incapacidade" in (h.get("texto") or "")]
        assert len(hs) == 1, j["periodos"]["historico"]
        msgs = " ".join(j.get("mudancas") or []) + hs[0]["texto"]
        assert "incapacidade" in msgs.lower()
        assert _regra(_get(cid))["cumpre"] is True
        d = _desf(cid, hs[0]["hid"])
        assert d.status_code == 200, d.text
        assert d.json()["incapacidade"] == antes, (d.json()["incapacidade"], antes)
        assert _regra(_get(cid))["cumpre"] is False
