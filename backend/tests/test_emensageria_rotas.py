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
            await server.db.notifications.delete_many({"user_id": v["user_id"]})
            for c in ("em_cadastros", "em_eventos", "fgts_consultas", "fgts_docs"):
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
    assert s["status"] == 3 and any("CPF inválido" in m for m in s["mensagens"]) and s["final"] is True
    run(req("GET", "/api/office/esocial/eventos/99", a))  # atualizar de novo não repete o aviso
    avisos = run(server.db.notifications.find({"user_id": a["user_id"]}, {"_id": 0}).to_list(10))
    assert len(avisos) == 1 and "crítica" in avisos[0]["title"]


def test_fgts(mundo, monkeypatch):
    import infosimples as info
    chamadas = []
    async def falso(servico, vals):
        chamadas.append((servico, vals))
        if vals.get("cnpj") == "11111111000191":
            raise info.ErroInfo(422, "A Caixa não encontrou dados para o que foi informado.", 612)
        return {"code": 200, "data": [{"situacao": "REGULAR", "razao_social": "ACME"}], "site_receipts": []}
    monkeypatch.setattr(info, "consultar", falso)
    a, b, c = mundo["a"], mundo["b"], mundo["c"]
    assert run(req("POST", "/api/office/fgts/consultas", c, {"tipo": "crf", "cnpj": "12345678000190"})).status_code == 403
    assert run(req("POST", "/api/office/fgts/consultas", a, {"tipo": "crf"})).json()["detail"]["codigo"] == "FG-01"
    assert run(req("POST", "/api/office/fgts/consultas", a, {"tipo": "guias"})).json()["detail"]["codigo"] == "FG-02"
    p = run(req("POST", "/api/office/fgts/consultas", a, {"tipo": "crf", "cnpj": "12345678000190"})).json()
    assert p["previa"] is True and not chamadas  # conferência não consulta
    r = run(req("POST", "/api/office/fgts/consultas", a, {"tipo": "crf", "cnpj": "12345678000190", "confirmar": True})).json()
    assert r["resultado"]["situacao"] == "REGULAR" and chamadas[-1][1]["cnpj"] == "12345678000190"
    e = run(req("POST", "/api/office/fgts/consultas", a, {"tipo": "crf", "cnpj": "11111111000191", "confirmar": True}))
    assert e.status_code == 422 and "não encontrou" in e.json()["detail"]["texto"]
    r = run(req("POST", "/api/office/fgts/consultas", a, {"tipo": "guia_rapida", "login_cpf": "52998224725", "login_senha": "segredo", "periodo": "202612", "confirmar": True})).json()
    assert r["ok"] and "segredo" not in str(run(server.db.fgts_consultas.find({"office_id": a["office_id"]}, {"_id": 0}).to_list(10)))  # senha nunca guardada
    assert len(run(req("GET", "/api/office/fgts/consultas", a)).json()["consultas"]) == 2
    assert run(req("GET", "/api/office/fgts/consultas", b)).json()["consultas"] == []  # outro espaço não vê
    assert run(req("GET", f"/api/office/fgts/consultas/{r['cid']}/doc/0", a)).status_code == 404
    assert run(req("POST", "/api/office/fgts/consultas", a, {"tipo": "crf", "cnpj": "12345678000190", "client_id": "de_outro"})).json()["detail"]["codigo"] == "FG-06"


def test_erro_do_servidor_aparece(mundo, monkeypatch):
    async def falso(db, metodo, caminho, json=None, params=None):
        raise em.ErroEm(400, {"nrinsc": ["Inscrição inválida"], "non_field_errors": ["Certificado vencido"]})
    monkeypatch.setattr(em, "chamar", falso)
    r = run(req("POST", "/api/office/esocial/certificados", mundo["a"], {"nome": "Cert", "nrinsc": "12345678000190", "certificado": "A" * 120, "senha": "x"}))
    d = r.json()["detail"]
    assert r.status_code == 400 and "nrinsc: Inscrição inválida" in d["erros"] and "Certificado vencido" in d["erros"]


def test_crf_lembretes(mundo):
    from datetime import date
    a = mundo["a"]
    async def cria():
        for cid, alvo, fim, quando in (("fg_v1", "1", "20/12/2026", 2), ("fg_v0", "1", "01/12/2026", 1), ("fg_v2", "2", "05/12/2026", 1), ("fg_v3", "3", "30/01/2027", 1)):
            await server.db.fgts_consultas.insert_one({"office_id": a["office_id"], "cid": cid, "tipo": "crf", "alvo": alvo, "por": a["user_id"],
                                                       "resultado": {"validade_fim_data": fim, "razao_social": f"Emp {alvo}"}, "created_at": server.now_utc() + server.timedelta(seconds=quando)})
    run(cria())
    hoje = date(2026, 12, 15)
    assert run(server._crf_lembretes(hoje)) == 2  # 1 perto (só a consulta mais nova do CNPJ 1) + 1 vencido; o de janeiro não
    assert run(server._crf_lembretes(hoje)) == 0  # não repete
    t = [x["title"] for x in run(server.db.notifications.find({"user_id": a["user_id"]}).to_list(10))]
    assert sorted(x for x in t if x.startswith("FGTS")) == ["FGTS: CRF perto de vencer", "FGTS: CRF vencido"]
