import asyncio

import httpx
import pytest

import infosimples as info


def run(c):
    return asyncio.get_event_loop().run_until_complete(c) if False else asyncio.run(c)


class _Cli:
    def __init__(self, resp=None, exc=None):
        self.resp, self.exc, self.form = resp, exc, None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def post(self, url, data=None):
        self.url, self.form = url, data
        if self.exc:
            raise self.exc
        return self.resp


def _mock(monkeypatch, resp=None, exc=None):
    cli = _Cli(resp, exc)
    monkeypatch.setattr(info.httpx, "AsyncClient", lambda **k: cli)
    return cli


def test_sem_token(monkeypatch):
    monkeypatch.delenv("INFOSIMPLES_TOKEN", raising=False)
    assert not info.configurado()
    with pytest.raises(info.ErroInfo) as e:
        run(info.consultar("crf", {"cnpj": "1"}))
    assert e.value.status == 503


def test_sucesso_form_e_resumo(monkeypatch):
    monkeypatch.setenv("INFOSIMPLES_TOKEN", "tk")
    body = {"code": 200, "data": [{"situacao": "REGULAR", "crf": "9", "razao_social": "ACME"}], "site_receipts": ["https://r/1.pdf"]}
    cli = _mock(monkeypatch, httpx.Response(200, json=body))
    out = run(info.consultar("crf", {"cnpj": "123", "vazio": ""}))
    assert cli.url.endswith("caixa/regularidade") and cli.form["token"] == "tk" and "vazio" not in cli.form
    r = info.resumo("crf", out)
    assert r["situacao"] == "REGULAR" and r["documentos"] == ["https://r/1.pdf"] and r["parcial"] is False


@pytest.mark.parametrize("code,st", [(601, 503), (622, 429), (615, 502), (607, 422), (999, 422)])
def test_codigos(monkeypatch, code, st):
    monkeypatch.setenv("INFOSIMPLES_TOKEN", "tk")
    _mock(monkeypatch, httpx.Response(200, json={"code": code, "code_message": "msg"}))
    with pytest.raises(info.ErroInfo) as e:
        run(info.consultar("guias", {}))
    assert e.value.status == st and "tk" not in e.value.texto


def test_timeout_e_conexao(monkeypatch):
    monkeypatch.setenv("INFOSIMPLES_TOKEN", "tk")
    _mock(monkeypatch, exc=httpx.ReadTimeout("t"))
    with pytest.raises(info.ErroInfo) as e:
        run(info.consultar("crf", {}))
    assert e.value.status == 504
    _mock(monkeypatch, exc=httpx.ConnectError("c"))
    with pytest.raises(info.ErroInfo) as e:
        run(info.consultar("crf", {}))
    assert e.value.status == 502
    _mock(monkeypatch, httpx.Response(200, text="não json"))
    with pytest.raises(info.ErroInfo):
        run(info.consultar("crf", {}))


def test_resumo_guias():
    gr = info.resumo("guia_rapida", {"data": [{"competencia": "12/2026", "valor_total": "10", "guia_pdf_url": "https://g.pdf"}]})
    assert gr["documentos"] == ["https://g.pdf"] and not gr["parcial"]
    assert info.resumo("guia_rapida", {"data": [{}]})["parcial"]
    g = info.resumo("guias", {"data": [{"total_guias": 1, "guias": [{"numero": "1", "valor_total": "5"}]}]})
    assert g["guias"][0]["numero"] == "1" and not g["parcial"]
    assert info.resumo("guias", {"data": []})["parcial"]


def test_certificado_cifrado(monkeypatch):
    import aes_bridge
    monkeypatch.delenv("INFOSIMPLES_CHAVE_CRIPTO", raising=False)
    with pytest.raises(info.ErroInfo) as e:
        info.certificado(b"pfx", "s")
    assert e.value.status == 503
    monkeypatch.setenv("INFOSIMPLES_CHAVE_CRIPTO", "chave-de-teste")
    c = info.certificado(b"\x01\x02pfx", "senha1")
    assert "=" not in c["pkcs12_cert"] and "+" not in c["pkcs12_pass"] and "senha1" not in c["pkcs12_pass"]
    volta = lambda x: aes_bridge.decrypt(x.replace("-", "+").replace("_", "/") + "=" * (-len(x) % 4), "chave-de-teste").decode()
    assert volta(c["pkcs12_pass"]) == "senha1"
