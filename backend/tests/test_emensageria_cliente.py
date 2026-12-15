"""eMensageria: testes unitários do cliente (backend/emensageria.py) com a API externa simulada (respx). Valores sintéticos; nenhum segredo real."""
import asyncio
import os
import sys

import httpx
import pytest
import respx

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import emensageria as em  # noqa: E402


class FakeColl:
    def __init__(self):
        self.doc = None

    async def find_one(self, f, p=None):
        return self.doc

    async def update_one(self, f, u, upsert=False):
        self.doc = {**(self.doc or {}), **u["$set"]}


class FakeDb:
    def __init__(self):
        self.integracoes = FakeColl()


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("EMENSAGERIA_TENANT_SLUG", "t-teste")
    monkeypatch.setenv("EMENSAGERIA_API_TOKEN", "tok-sintetico-0001")
    monkeypatch.setenv("JWT_SECRET", "x" * 32)
    monkeypatch.delenv("EMENSAGERIA_ENVIRONMENT_SLUG", raising=False)
    monkeypatch.delenv("EMENSAGERIA_CRYPT_KEY", raising=False)


def run(c):
    return asyncio.run(c)


def test_ambiente_padrao_e_tenant(monkeypatch):
    assert em.ambiente() == "producao-restrita"
    monkeypatch.setenv("EMENSAGERIA_ENVIRONMENT_SLUG", "producao")
    assert em.ambiente() == "producao"
    assert em.esocial("/eventos/") == "/esocial/api/t-teste/producao/eventos/"
    monkeypatch.setenv("EMENSAGERIA_TENANT_SLUG", " ")
    with pytest.raises(em.ErroEm) as e:
        em.tenant()
    assert e.value.status == 503


def test_token_do_ambiente_e_sem_token(monkeypatch):
    db = FakeDb()
    assert run(em.token_atual(db)) == "tok-sintetico-0001"
    monkeypatch.setenv("EMENSAGERIA_API_TOKEN", "")
    with pytest.raises(em.ErroEm):
        run(em.token_atual(db))


def test_limpar_oculta_segredos():
    d = em.limpar({"senha": "s", "password": "p", "token": "a" * 30, "certificado": "b" * 40, "nome": "ok", "itens": [{"token": "c" * 25}], "id": 3})
    assert "senha" not in d and "password" not in d
    assert d["token"] == "•••" and d["certificado"] == "•••" and d["itens"][0]["token"] == "•••"
    assert d["nome"] == "ok" and d["id"] == 3
    assert em.limpar("texto") == "texto"


def test_mensagens_formatos():
    assert em.mensagens({"detail": "Token inválido"}, 401) == ["Token inválido"]
    assert em.mensagens({"non_field_errors": ["a", "b"]}, 400) == ["a", "b"]
    assert em.mensagens({"nrinsc": ["obrigatório"]}, 400) == ["nrinsc: obrigatório"]
    assert em.mensagens({"campo": {"sub": ["x"]}}, 400) == ["campo: sub.x"]
    assert em.mensagens({"status": 1, "mensagem_erro": "senha errada"}, 201) == ["senha errada"]
    assert em.mensagens({}, 500) == ["A eMensageria respondeu com erro HTTP 500."]
    assert em.mensagens(None, 502) == ["A eMensageria respondeu com erro HTTP 502."]


@respx.mock
def test_chamar_sucesso_headers_e_limpeza():
    rota = respx.get(f"{em.BASE}/x/").mock(return_value=httpx.Response(200, json={"id": 1, "senha": "s"}))
    r = run(em.chamar(FakeDb(), "GET", "/x/"))
    assert r == {"id": 1}
    h = rota.calls[0].request.headers
    assert h["Authorization"] == "Token tok-sintetico-0001" and h["User-Agent"] == "Mozilla/5.0"


@respx.mock
def test_chamar_erro_json_texto_e_redirecionamento():
    respx.post(f"{em.BASE}/e/").mock(return_value=httpx.Response(400, json={"evento": ["inválido"]}))
    with pytest.raises(em.ErroEm) as e:
        run(em.chamar(FakeDb(), "POST", "/e/", {"a": 1}))
    assert e.value.status == 400 and e.value.dados == {"evento": ["inválido"]}
    respx.get(f"{em.BASE}/t/").mock(return_value=httpx.Response(500, text="Erro interno"))
    with pytest.raises(em.ErroEm) as e:
        run(em.chamar(FakeDb(), "GET", "/t/"))
    assert e.value.dados == {"detail": "Erro interno"}
    respx.get(f"{em.BASE}/v/").mock(return_value=httpx.Response(502, text=""))
    with pytest.raises(em.ErroEm) as e:
        run(em.chamar(FakeDb(), "GET", "/v/"))
    assert "HTTP 502" in e.value.dados["detail"]
    respx.get(f"{em.BASE}/r/").mock(return_value=httpx.Response(302, headers={"Location": "https://outro.exemplo/"}))
    with pytest.raises(em.ErroEm) as e:  # não segue redirecionamento: o token não vai para outro endereço
        run(em.chamar(FakeDb(), "GET", "/r/"))
    assert e.value.status == 302


@respx.mock
def test_chamar_timeout_e_conexao():
    respx.get(f"{em.BASE}/a/").mock(side_effect=httpx.ReadTimeout("t"))
    with pytest.raises(em.ErroEm) as e:
        run(em.chamar(FakeDb(), "GET", "/a/"))
    assert e.value.status == 504 and "não foi confirmado" in e.value.dados["detail"]
    respx.get(f"{em.BASE}/b/").mock(side_effect=httpx.ConnectError("c"))
    with pytest.raises(em.ErroEm) as e:
        run(em.chamar(FakeDb(), "GET", "/b/"))
    assert e.value.status == 502


@respx.mock
def test_renovar_guarda_cifrado_e_usa_o_novo(monkeypatch):
    db = FakeDb()
    url = f"{em.BASE}/api-token-auth/t-teste/producao-restrita/refresh/"
    rota = respx.post(url).mock(return_value=httpx.Response(200, json={"token": "tok-novo-0002", "previous_token_valid_until": "2026-12-15T12:05:00Z"}))
    r = run(em.renovar(db))
    assert r == {"ok": True, "anterior_valido_ate": "2026-12-15T12:05:00Z"}
    assert rota.calls[0].request.content == b"" and "tok-novo-0002" not in db.integracoes.doc["cifrado"]
    assert run(em.token_atual(db)) == "tok-novo-0002"
    monkeypatch.setenv("EMENSAGERIA_API_TOKEN", "tok-trocado-0003")  # token novo no cofre: o guardado deixa de valer
    assert run(em.token_atual(db)) == "tok-trocado-0003"


@respx.mock
def test_renovar_erros():
    url = f"{em.BASE}/api-token-auth/t-teste/producao-restrita/refresh/"
    respx.post(url).mock(return_value=httpx.Response(409, json={"detail": "token_already_rotated", "token": "z" * 30}))
    with pytest.raises(em.ErroEm) as e:
        run(em.renovar(FakeDb()))
    assert e.value.status == 409 and e.value.dados["token"] == "•••"
    respx.post(url).mock(return_value=httpx.Response(200, text="nada"))
    with pytest.raises(em.ErroEm) as e:
        run(em.renovar(FakeDb()))
    assert e.value.dados == {"detail": "HTTP 200"}


@respx.mock
def test_bloqueio_antirrobo_vira_mensagem_clara():
    respx.get(f"{em.BASE}/c/").mock(return_value=httpx.Response(403, text="<html><title>Just a moment...</title>challenges.cloudflare.com</html>", headers={"cf-ray": "1"}))
    with pytest.raises(em.ErroEm) as e:
        run(em.chamar(FakeDb(), "GET", "/c/"))
    assert "proteção de acesso" in e.value.dados["detail"] and "<html" not in e.value.dados["detail"]


def test_destino_pelo_repasse(monkeypatch):
    monkeypatch.setenv("EMENSAGERIA_RELAY_URL", "https://vps.exemplo/")
    monkeypatch.setenv("EMENSAGERIA_RELAY_TOKEN", "x")
    assert em.destino() == ("https://vps.exemplo/em", {"X-Relay-Token": "x"})
    monkeypatch.setenv("EMENSAGERIA_RELAY_URL", "https://vps.exemplo/em/")
    assert em.destino()[0] == "https://vps.exemplo/em"
    monkeypatch.setenv("EMENSAGERIA_RELAY_URL", "http://inseguro")
    assert em.destino() == (em.BASE, {})


def test_proxy_de_saida(monkeypatch):
    monkeypatch.setenv("EMENSAGERIA_PROXY_URL", "http://u:s@1.2.3.4:3128")
    assert em.proxy() == "http://u:s@1.2.3.4:3128"
    for v in ("ftp://x", "https://site.com.br", "http://h:porta"):
        monkeypatch.setenv("EMENSAGERIA_PROXY_URL", v)
        assert em.proxy() is None
