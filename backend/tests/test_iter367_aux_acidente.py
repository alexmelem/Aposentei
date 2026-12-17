# Iter367: regra Auxílio-acidente no Tempo (sequela, categoria, qualidade na data do acidente, sem carência), PUT incapacidade com
# sequela/acidente_data/categoria, laudo plantado com sequela, PDF da invalidez com nome e CPF do cliente, _regras_caso_txt. Sem IA.
import asyncio
import io
import sys
from datetime import datetime, timedelta

import pytest
import requests

from test_iter363_tempo_historico import API, H, OID, ST, _caso, _get, _per, _up, db, limpeza  # noqa: F401

ACI = "Auxílio-acidente"
INV = "Aposentadoria por incapacidade permanente (invalidez)"


def _novo(nome, pers):
    _, cid = _caso(f"i367 {nome}")
    r = requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json=_per(pers))
    assert r.status_code == 200, r.text
    return cid


def _v(ini, fim, pid="v1"):
    return {"pid": pid, "inicio": ini, "fim": fim, "empresa": "TEST i367 Ltda", "tipo": "comum"}


def _inc(cid, **kw):
    body = {"total_permanente": False, "temporaria": False, "sequela": False, "acidente_data": "", "categoria": "", "inicio": "",
            "acidente_trabalho": False, "doenca_grave": False, "ajuda_terceiro": False, "desempregado": False, **kw}
    return requests.put(f"{API}/casos/{cid}/periodos/incapacidade", headers=H, timeout=30, json=body)


def _aci(cid):
    res = _get(cid)["resumo"]
    nomes = [x["regra"] for x in res["regras"]]
    assert nomes.count(ACI) == 1, nomes
    assert nomes.index(INV) + 1 == nomes.index(ACI), nomes  # logo depois da invalidez
    r = res["regras"][nomes.index(ACI)]
    assert r["aux_acidente"] is True
    assert res["melhor"] != ACI
    return r, res


# Regra no resumo
class TestRegra:
    def test_sem_incapacidade(self):
        cid = _novo("sem", [_v("2000-01-01", "2010-12-31")])
        r, _ = _aci(cid)
        assert r["cumpre"] is False and "sequela" in r["falta"] and "categoria" in r["falta"], r

    def test_empregado_cumpre_e_nao_melhor(self):
        cid = _novo("emp", [_v("2023-12-01", "2024-03-31")])  # só 4 contribuições: sem carência
        assert _inc(cid, sequela=True, acidente_data="2024-02-10", categoria="empregado").status_code == 200
        r, res = _aci(cid)
        assert r["cumpre"] is True and r["falta"] == "", r
        assert "10/02/2024" in r["necessario"] and "50%" in r["necessario"]
        assert res["melhor"] is None, res["melhor"]

    @pytest.mark.parametrize("cat", ["domestico", "avulso"])
    def test_outras_categorias_com_direito(self, cat):
        cid = _novo(f"c{cat}", [_v("2020-01-01", "2024-03-31")])
        _inc(cid, sequela=True, acidente_data="2024-02-10", categoria=cat)
        assert _aci(cid)[0]["cumpre"] is True

    @pytest.mark.parametrize("cat", ["individual", "facultativo"])
    def test_categoria_sem_direito(self, cat):
        cid = _novo(f"s{cat}", [_v("2020-01-01", "2024-03-31")])
        _inc(cid, sequela=True, acidente_data="2024-02-10", categoria=cat)
        r, _ = _aci(cid)
        assert r["cumpre"] is False and "categoria sem direito" in r["falta"], r

    def test_sem_sequela(self):
        cid = _novo("nseq", [_v("2020-01-01", "2024-03-31")])
        _inc(cid, sequela=False, acidente_data="2024-02-10", categoria="empregado")
        r, _ = _aci(cid)
        assert r["cumpre"] is False and "sequela" in r["falta"] and "categoria" not in r["falta"], r

    def test_graca_12_meses(self):
        cid = _novo("g12", [_v("2015-01-01", "2019-12-31")])  # 60 contribuições: graça 12
        _inc(cid, sequela=True, acidente_data="2021-01-10", categoria="empregado")
        assert _aci(cid)[0]["cumpre"] is True
        _inc(cid, sequela=True, acidente_data="2021-02-10", categoria="empregado")
        r, _ = _aci(cid)
        assert r["cumpre"] is False and "qualidade" in r["falta"], r
        _inc(cid, sequela=True, acidente_data="2021-02-10", categoria="empregado", desempregado=True)  # +12
        assert _aci(cid)[0]["cumpre"] is True

    def test_graca_24_mais_de_120(self):
        cid = _novo("g24", [_v("2000-01-01", "2019-12-31")])  # 240 contribuições: graça 24
        _inc(cid, sequela=True, acidente_data="2022-01-10", categoria="empregado")
        assert _aci(cid)[0]["cumpre"] is True
        _inc(cid, sequela=True, acidente_data="2022-02-10", categoria="empregado")
        assert "qualidade" in _aci(cid)[0]["falta"]
        _inc(cid, sequela=True, acidente_data="2023-01-10", categoria="empregado", desempregado=True)  # 36 + 1
        assert _aci(cid)[0]["cumpre"] is True

    def test_especial_dispensa_qualidade(self):
        cid = _novo("esp", [_v("2000-01-01", "2005-12-31")])
        _inc(cid, sequela=True, acidente_data="2024-02-10", categoria="especial")
        assert _aci(cid)[0]["cumpre"] is True
        _inc(cid, sequela=True, acidente_data="2024-02-10", categoria="empregado")
        assert "qualidade" in _aci(cid)[0]["falta"]

    def test_sem_data_acidente_usa_dii(self):
        cid = _novo("dii", [_v("2015-01-01", "2019-12-31")])
        _inc(cid, sequela=True, inicio="2021-01-10", categoria="empregado")
        assert _aci(cid)[0]["cumpre"] is True
        _inc(cid, sequela=True, inicio="2021-03-10", categoria="empregado")
        assert "qualidade" in _aci(cid)[0]["falta"]


# PUT incapacidade: validação e persistência
class TestPut:
    def test_persiste(self):
        cid = _novo("put", [_v("2020-01-01", "2024-03-31")])
        r = _inc(cid, sequela=True, acidente_data="2024-02-10", categoria="avulso")
        assert r.status_code == 200, r.text
        inc = _get(cid)["incapacidade"]
        assert inc["sequela"] is True and inc["acidente_data"] == "2024-02-10" and inc["categoria"] == "avulso", inc

    def test_futura_422(self):
        cid = _novo("fut", [_v("2020-01-01", "2024-03-31")])
        fut = (datetime.now() + timedelta(days=10)).date().isoformat()
        r = _inc(cid, sequela=True, acidente_data=fut, categoria="empregado")
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "TI-02", r.text

    @pytest.mark.parametrize("kw", [{"categoria": "autonomo"}, {"acidente_data": "10/02/2024"}])
    def test_invalidos_422(self, kw):
        cid = _novo("inv", [_v("2020-01-01", "2024-03-31")])
        assert _inc(cid, sequela=True, **kw).status_code == 422

    def test_data_inexistente(self):
        cid = _novo("dx", [_v("2020-01-01", "2024-03-31")])
        r = _inc(cid, sequela=True, acidente_data="2024-02-30", categoria="empregado")
        assert r.status_code == 422, f"data inexistente aceita: {r.status_code}"


# Laudo plantado com sequela
class TestLaudo:
    def test_laudo_sequela(self):
        cid = _novo("laudo", [_v("2020-01-01", "2024-03-31")])
        did = _up(cid, "laudos", {"deficiencia": False, "incapacidade": {"sequela": True, "acidente_data": "10/02/2024"}})
        r = requests.post(f"{API}/casos/{cid}/tempo-docs/{did}/ler", headers=H, timeout=60)
        assert r.status_code == 200, r.text
        inc = r.json()["periodos"]["incapacidade"]
        assert inc["sequela"] is True and inc["acidente_data"] == "2024-02-10", inc
        assert "auxílio-acidente" in " ".join(r.json().get("mudancas") or []), r.json().get("mudancas")
        r2, _ = _aci(cid)
        assert "sequela" not in r2["falta"] and "categoria" in r2["falta"], r2


# PDF da invalidez com nome e CPF do cliente
class TestPdf:
    def test_pdf_nome_cpf(self):
        import pypdf
        cli, cid = _caso("PDF Nome")
        db.office_clients.update_one({"client_id": cli, "office_id": OID}, {"$set": {"cpf": "11144477735"}})
        url = requests.post(f"{API}/casos/{cid}/invalidez/relatorio-link", headers=H, timeout=30).json()["url"]
        p = requests.get(API[:-4] + url, timeout=60)
        assert p.status_code == 200 and p.content[:4] == b"%PDF"
        txt = "".join(pg.extract_text() or "" for pg in pypdf.PdfReader(io.BytesIO(p.content)).pages)
        assert "TEST_i363 PDF Nome" in txt, txt[:600]
        assert "***.444.777-**" in txt, txt[:600]  # relatorio_pdf._mascara (LGPD): CPF mascarado


# Texto das regras para parecer/peça
class TestTxt:
    def test_regras_caso_txt(self):
        cid = _novo("txt", [_v("2020-01-01", "2024-03-31")])
        _inc(cid, sequela=True, acidente_data="2024-02-10", categoria="empregado")
        import subprocess  # processo próprio: o motor do server fica preso ao 1º event loop quando outro teste já usou asyncio.run
        code = ("import sys,asyncio;sys.path.insert(0,'/app/backend');import server;"
                f"print(asyncio.run(server._regras_caso_txt({{'chave':'o:{OID}','caso_id':'{cid}','user_id':'{ST['owner']['user_id']}','office_id':'{OID}'}})))")
        txt = subprocess.run([sys.executable, "-W", "ignore", "-c", code], capture_output=True, text=True, timeout=120, cwd="/app/backend").stdout
        assert f"- {ACI}: cumpre" in txt, txt[:1500]
