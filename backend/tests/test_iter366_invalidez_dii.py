# Iter366: auxílio por incapacidade temporária ao lado da invalidez (mesma DII/carência/qualidade), cálculo da invalidez só até a DII,
# relatório PDF da invalidez (link com ticket), laudo com incapacidade temporária e regras do RGPS no texto do relatório (_regras_caso_txt). Sem IA.
import asyncio
import os
import sys
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests

from test_iter363_tempo_historico import API, H, MADE, OID, ST, _caso, _get, _per, _up, db, limpeza  # noqa: F401

AUX = "Auxílio por incapacidade temporária (auxílio-doença)"
INV = "Aposentadoria por incapacidade permanente (invalidez)"
H2 = {"Authorization": f"Bearer {ST['outro']['token']}"}


def _novo(nome, pers, sexo="M"):
    _, cid = _caso(f"i366 {nome}")
    p = _per(pers)
    p["sexo"] = sexo
    r = requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json=p)
    assert r.status_code == 200, r.text
    return cid


def _v(ini, fim, pid="v1"):
    return {"pid": pid, "inicio": ini, "fim": fim, "empresa": "TEST i366 Ltda", "tipo": "comum"}


def _inc(cid, **kw):
    body = {"total_permanente": False, "temporaria": False, "inicio": "", "acidente_trabalho": False, "doenca_grave": False, "ajuda_terceiro": False, "desempregado": False, **kw}
    return requests.put(f"{API}/casos/{cid}/periodos/incapacidade", headers=H, timeout=30, json=body)


def _regs(cid):
    rs = _get(cid)["resumo"]["regras"]
    nomes = [x["regra"] for x in rs]
    assert nomes.count(AUX) == 1 and nomes.count(INV) == 1, nomes
    assert nomes.index(AUX) + 1 == nomes.index(INV), nomes  # auxílio logo antes da invalidez
    aux, inv = rs[nomes.index(AUX)], rs[nomes.index(INV)]
    assert aux["auxilio"] is True and inv["invalidez"] is True
    return aux, inv


def _lote(cid, de, ate, valor):
    r = requests.post(f"{API}/casos/{cid}/salarios/lote", headers=H, timeout=60, json={"de": de, "ate": ate, "valor": valor})
    assert r.status_code == 200, r.text


def _ben(cid):
    r = requests.get(f"{API}/casos/{cid}/salarios", headers=H, timeout=60)
    assert r.status_code == 200, r.text
    its = [x for x in r.json()["beneficios"]["itens"] if x["regra"] == INV]
    assert len(its) == 1
    return its[0], r.json()


# Auxílio-doença ao lado da invalidez
class TestAuxilio:
    def test_sem_incapacidade(self):
        cid = _novo("semInc", [_v("2000-01-01", "2010-12-31")])
        aux, inv = _regs(cid)
        assert aux["cumpre"] is False and "temporária" in aux["falta"], aux
        assert inv["cumpre"] is False

    def test_temporaria_put_e_regra(self):
        cid = _novo("temp", [_v("2000-01-01", "2010-12-31")])
        r = _inc(cid, temporaria=True, inicio="2011-03-01")
        assert r.status_code == 200, r.text
        assert r.json()["incapacidade"]["temporaria"] is True and r.json()["incapacidade"]["total_permanente"] is False
        aux, inv = _regs(cid)
        assert aux["cumpre"] is True and aux["falta"] == "", aux
        assert inv["cumpre"] is False and "total e permanente" in inv["falta"], inv
        assert "01/03/2011" in aux["necessario"] and "59 a 63" in aux["necessario"]

    def test_permanente_satisfaz_auxilio(self):
        cid = _novo("perm", [_v("2000-01-01", "2010-12-31")])
        _inc(cid, total_permanente=True, inicio="2011-03-01")
        aux, inv = _regs(cid)
        assert aux["cumpre"] is True and inv["cumpre"] is True

    def test_mesma_carencia_e_qualidade(self):
        cid = _novo("car", [_v("2020-01-01", "2020-06-30")])
        _inc(cid, temporaria=True, inicio="2020-08-01")
        aux, _ = _regs(cid)
        assert aux["cumpre"] is False and "6 contribuição(ões) de carência" in aux["falta"], aux
        _inc(cid, temporaria=True, inicio="2020-08-01", doenca_grave=True)
        aux, _ = _regs(cid)
        assert aux["cumpre"] is True, aux
        # qualidade: 5 anos sem contribuir
        _inc(cid, temporaria=True, inicio="2025-08-01", doenca_grave=True)
        aux, inv = _regs(cid)
        assert "qualidade de segurado" in aux["falta"] and aux["cumpre"] is False, aux


# Valor da invalidez só até a DII
class TestAteDii:
    def test_salarios_depois_da_dii_nao_entram(self):
        cid = _novo("dii", [_v("2000-01-01", "2024-12-31")])
        _lote(cid, "01/2000", "12/2019", 1000)
        _lote(cid, "01/2020", "12/2024", 7000)
        _inc(cid, total_permanente=True)  # sem DII
        b0, _ = _ben(cid)
        _inc(cid, total_permanente=True, inicio="2020-01-15")
        b, j = _ben(cid)
        assert b["cumpre"] is True, b
        assert abs(b["media"] - 1000) < 1, b  # só os de antes da DII
        assert b0["media"] > b["media"] + 500, (b0["media"], b["media"])
        assert "contados só até a DII" in b["fundamento"] and "15/01/2020" in b["fundamento"], b["fundamento"]
        assert "(240)" in b["fundamento"], b["fundamento"]  # 240 salários antes de 01/2020
        assert b["coeficiente"] == 60.0, b  # 20 anos até a DII (M) -> 60%
        assert b0["coeficiente"] == 70.0, b0  # sem DII conta até 2024 (25 anos)

    def test_sem_dii_aviso(self):
        cid = _novo("semdii", [_v("2000-01-01", "2010-12-31")])
        _lote(cid, "01/2000", "12/2010", 3000)
        _inc(cid, total_permanente=True)
        b, _ = _ben(cid)
        assert "Informe a DII" in b["fundamento"], b["fundamento"]

    def test_periodo_depois_da_dii_ignorado(self):
        cid = _novo("pdii", [_v("2000-01-01", "2015-12-31"), _v("2021-01-01", "2024-12-31", "v2")])
        _lote(cid, "01/2000", "12/2015", 3000)
        _lote(cid, "01/2021", "12/2024", 3000)
        _inc(cid, total_permanente=True, inicio="2016-06-01")
        b, _ = _ben(cid)
        assert "Tempo (16 anos)" in b["fundamento"], b["fundamento"]


# Relatório PDF da invalidez
class TestRelatorio:
    @pytest.fixture(scope="class")
    def caso(self):
        cid = _novo("pdf", [_v("2000-01-01", "2021-06-30")])
        _lote(cid, "01/2000", "06/2021", 3000)
        _inc(cid, total_permanente=True, inicio="2021-08-01", ajuda_terceiro=True)
        return cid

    def test_link_e_pdf(self, caso):
        r = requests.post(f"{API}/casos/{caso}/invalidez/relatorio-link", headers=H, timeout=30)
        assert r.status_code == 200, r.text
        url = r.json()["url"]
        assert url.startswith("/api/invalidez/pdf/")
        p = requests.get(API[:-4] + url, timeout=60)
        assert p.status_code == 200, p.text[:300]
        assert p.headers["content-type"].startswith("application/pdf") and p.content[:4] == b"%PDF"
        assert len(p.content) > 2000

    def test_pdf_sem_salarios_e_sem_inc(self):
        cid = _novo("pdf0", [_v("2000-01-01", "2010-12-31")])
        url = requests.post(f"{API}/casos/{cid}/invalidez/relatorio-link", headers=H, timeout=30).json()["url"]
        p = requests.get(API[:-4] + url, timeout=60)
        assert p.status_code == 200 and p.content[:4] == b"%PDF", p.text[:300]

    def test_ticket_invalido_401(self):
        r = requests.get(f"{API}/invalidez/pdf/abc.def.ghi", timeout=30)
        assert r.status_code == 401 and r.json()["detail"]["codigo"] == "TP-04", r.text

    def test_ticket_vencido_401(self, caso):
        sec = os.environ.get("JWT_SECRET")
        if not sec:
            pytest.skip("JWT_SECRET ausente")
        t = jwt.encode({"c": caso, "k": f"o:{OID}", "u": ST["owner"]["user_id"], "aud": "inv_pdf", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)}, sec, algorithm="HS256")
        assert requests.get(f"{API}/invalidez/pdf/{t}", timeout=30).status_code == 401

    def test_outro_escritorio_404_e_sem_auth(self, caso):
        assert requests.post(f"{API}/casos/{caso}/invalidez/relatorio-link", headers=H2, timeout=30).status_code == 404
        assert requests.post(f"{API}/casos/{caso}/invalidez/relatorio-link", timeout=30).status_code in (401, 403)


# Laudo com incapacidade temporária
class TestLaudoTemp:
    def test_laudo_temporaria(self):
        cid = _novo("laudoT", [_v("2000-01-01", "2026-06-30")])
        did = _up(cid, "laudo", {"deficiencia": False, "incapacidade": {"temporaria": True, "total_permanente": False, "inicio": "10/09/2025"}})
        r = requests.post(f"{API}/casos/{cid}/tempo-docs/{did}/ler", headers=H, timeout=60)
        assert r.status_code == 200, r.text
        inc = r.json()["periodos"]["incapacidade"]
        assert inc["temporaria"] is True and inc["total_permanente"] is False and inc["inicio"] == "2025-09-10", inc
        assert "temporária" in " ".join(r.json().get("mudancas") or []), r.json().get("mudancas")
        aux, inv = _regs(cid)
        assert aux["cumpre"] is True and inv["cumpre"] is False


# Regras do RGPS no texto do relatório/parecer
class TestRegrasTxt:
    def test_regras_caso_txt(self):
        cid = _novo("txt", [_v("2000-01-01", "2021-06-30")])
        _lote(cid, "01/2000", "06/2021", 3000)
        _inc(cid, total_permanente=True, inicio="2021-08-01")
        sys.path.insert(0, "/app/backend")
        import server  # noqa: E402
        txt = asyncio.run(server._regras_caso_txt({"chave": f"o:{OID}", "caso_id": cid, "user_id": ST["owner"]["user_id"], "office_id": OID}))
        assert AUX in txt and INV in txt and "Regras avaliadas" in txt, txt[:500]
        assert "Valores estimados" in txt, txt[:800]
