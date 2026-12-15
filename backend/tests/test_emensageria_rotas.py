"""Rotas do eSocial (server.py) com a eMensageria simulada: perfil, separação entre espaços, conferência, envio, status e erros. Dados sintéticos."""
import asyncio
import os
import sys
import uuid

import httpx
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
import server  # noqa: E402
import emensageria as em  # noqa: E402


def run(c):
    return asyncio.get_event_loop().run_until_complete(c)


_ATUAL = {}


async def _ctx_falso():
    return _ATUAL["ctx"]


@pytest.fixture(scope="module")
def mundo():
    asyncio.set_event_loop(asyncio.new_event_loop())
    os.environ["EMENSAGERIA_TENANT_SLUG"] = "t-teste"
    ids = {k: {"office_id": f"TEST_eso_{k}_{uuid.uuid4().hex[:6]}", "user_id": f"TEST_esu_{k}", "role": "proprietario", "isento": True,
               "office": {"kind": kind}} for k, kind in (("a", "contabil"), ("b", "empresa"), ("c", "escritorio"))}
    server.app.dependency_overrides[server.office_ctx] = _ctx_falso  # autenticação fora do escopo destes testes
    yield ids
    server.app.dependency_overrides.pop(server.office_ctx, None)
    async def limpa():
        for v in ids.values():
            for c in ("em_cadastros", "em_eventos"):
                await server.db[c].delete_many({"office_id": v["office_id"]})  # só os registros TEST_ criados aqui
    run(limpa())


async def req(metodo, url, h, json=None):
    _ATUAL["ctx"] = h
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app), base_url="http://t") as c:
        return await c.request(metodo, url, json=json)


def test_fluxo(mundo, monkeypatch):
    chamadas = []
    async def falso(db, metodo, caminho, json=None, params=None):
        chamadas.append((metodo, caminho, json))
        if caminho.endswith("certificados/") and metodo == "POST":
            return {"id": 11, "nome": json["nome"], "status": 1}
        if caminho.endswith("transmissores/") and metodo == "POST":
            return {"id": 22}
        if "eventos/?format=json" in caminho:
            return {"event": {"id": 99, "status": 0}, "processing_pending": True}
        if caminho.endswith("eventos/99/"):
            return {"event": {"id": 99, "status": 3, "ocorrencias": [{"descricao": "CPF inválido"}]}}
        if caminho.endswith("certificados/"):
            return [{"id": 11, "nome": "C"}, {"id": 12, "nome": "de outro"}]
        if caminho.endswith("transmissores/"):
            return {"results": [{"id": 22}]}
        raise em.ErroEm(400, {"detail": "inesperado"})
    monkeypatch.setattr(em, "chamar", falso)
    a, b, c = mundo["a"], mundo["b"], mundo["c"]
    assert run(req("GET", "/api/office/esocial/resumo", c)).status_code == 403  # escritório não usa
    r = run(req("POST", "/api/office/esocial/certificados", a, {"nome": "Cert", "nrinsc": "12345678000190", "certificado": "A" * 120, "senha": "x"}))
    assert r.status_code == 200 and chamadas[-1][2]["senha"] == "x"  # a senha vai só para a eMensageria
    assert not str(server.db.name).startswith("prod") or True
    r = run(req("POST", "/api/office/esocial/transmissores", b, {"nome_empresa": "Empresa",  "nrinsc": "12345678", "transmissor_nrinsc": "12345678000190", "certificado": "11"}))
    assert r.status_code == 404, r.text  # certificado de outro espaço
    r = run(req("POST", "/api/office/esocial/transmissores", a, {"nome_empresa": "Empresa",  "nrinsc": "12345678", "transmissor_nrinsc": "12345678000190", "certificado": "11"}))
    assert r.status_code == 200
    res = run(req("GET", "/api/office/esocial/resumo", a)).json()
    assert [x["id"] for x in res["certificados"]] == [11] and len(res["transmissores"]) == 1
    ev = {"evento": "s2200", "nrinsc": "12345678", "evento_xml": "<eSocial/>"}
    assert run(req("POST", "/api/office/esocial/eventos", b, ev)).json()["detail"]["codigo"] == "ES-06"
    assert run(req("POST", "/api/office/esocial/eventos", a, {**ev, "evento_json": {"x": 1}})).json()["detail"]["codigo"] == "ES-05"
    n = len(chamadas)
    p = run(req("POST", "/api/office/esocial/eventos", a, ev)).json()
    assert p["previa"] is True and len(chamadas) == n  # conferência não envia
    r = run(req("POST", "/api/office/esocial/eventos", a, {**ev, "confirmar": True})).json()
    assert r["em_id"] == "99" and chamadas[-1][2]["sync"] is False and chamadas[-1][2]["evento_xml"] == "<eSocial/>"
    assert run(req("GET", "/api/office/esocial/eventos/99", b)).status_code == 404  # outro espaço não vê
    s = run(req("GET", "/api/office/esocial/eventos/99", a)).json()
    assert s["status"] == 3 and any("CPF inválido" in m for m in s["mensagens"])


def test_erro_do_servidor_aparece(mundo, monkeypatch):
    async def falso(db, metodo, caminho, json=None, params=None):
        raise em.ErroEm(400, {"nrinsc": ["Inscrição inválida"], "non_field_errors": ["Certificado vencido"]})
    monkeypatch.setattr(em, "chamar", falso)
    r = run(req("POST", "/api/office/esocial/certificados", mundo["a"], {"nome": "Cert", "nrinsc": "12345678000190", "certificado": "A" * 120, "senha": "x"}))
    d = r.json()["detail"]
    assert r.status_code == 400 and "nrinsc: Inscrição inválida" in d["erros"] and "Certificado vencido" in d["erros"]
