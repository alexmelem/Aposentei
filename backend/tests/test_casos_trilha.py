import asyncio
import uuid

import httpx
import pytest

import server


def run(c):
    return asyncio.get_event_loop().run_until_complete(c)


_TOK = {}


async def _user_falso(request: server.Request):
    return _TOK[request.headers.get("authorization", "").replace("Bearer ", "")]


async def req(m, url, tok, body=None):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app), base_url="http://t") as c:
        return await c.request(m, url, json=body, headers={"Authorization": f"Bearer {tok}"})


@pytest.fixture(scope="module")
def mundo():
    asyncio.set_event_loop(asyncio.new_event_loop())
    server.app.dependency_overrides[server.get_user] = _user_falso  # autenticação fora do escopo
    async def cria():
        out = {}
        for k in ("a", "b"):
            uid = f"TEST_ct_{k}_{uuid.uuid4().hex[:6]}"
            tok = f"tok_{uuid.uuid4().hex}"
            _TOK[tok] = {"user_id": uid, "email": f"{uid}@t.com"}
            out[k] = {"user_id": uid, "tok": tok}
        oid = f"TEST_off_{uuid.uuid4().hex[:6]}"
        await server.db.offices.insert_one({"office_id": oid, "name": "X", "kind": "escritorio", "active": True, "owner_id": out["a"]["user_id"], "created_at": server.now_utc()})
        await server.db.office_members.insert_one({"office_id": oid, "user_id": out["a"]["user_id"], "email": "a@t.com", "role": "proprietario", "status": "ativo", "created_at": server.now_utc()})
        cid = f"case_TEST{uuid.uuid4().hex[:6]}"
        await server.db.office_cases.insert_one({"case_id": cid, "office_id": oid, "client_id": "c1", "title": "Caso", "created_by": out["a"]["user_id"], "created_at": server.now_utc()})
        out["oid"], out["cid"] = oid, cid
        return out
    m = run(cria())
    yield m
    async def limpa():
        await server.db.casos_trilhas.delete_many({"caso_id": {"$in": [m["cid"], "meu-caso"]}, "por": {"$in": [m["a"]["user_id"], m["b"]["user_id"]]}})
        await server.db.casos_trilhas.delete_many({"chave": {"$in": [f"u:{m['a']['user_id']}", f"u:{m['b']['user_id']}", f"o:{m['oid']}"]}})
        for c in ("users", "user_sessions", "office_members"):
            await server.db[c].delete_many({"user_id": {"$in": [m["a"]["user_id"], m["b"]["user_id"]]}})
        await server.db.offices.delete_many({"office_id": m["oid"]})
        await server.db.office_cases.delete_many({"case_id": m["cid"]})
        await server.db.operacoes_uso.delete_many({"user_id": {"$in": [m["a"]["user_id"], m["b"]["user_id"]]}})
    run(limpa())
    server.app.dependency_overrides.pop(server.get_user, None)


S = "leitura-cnis-e-vinculos"


def test_trilha_isolada_e_etapas(mundo):
    a, b, cid = mundo["a"]["tok"], mundo["b"]["tok"], mundo["cid"]
    r = run(req("POST", f"/api/casos/{cid}/servicos/{S}/avancar", a, {"dados_informados": {"sexo": "F"}, "rascunho_pronto": True, "idempotency_key": "k1"}))
    assert r.status_code == 200 and r.json()["etapa_atual"] == "meio"
    assert run(req("GET", f"/api/casos/{cid}/servicos/{S}/trilha", b)).status_code == 404  # outro usuário não vê o caso
    assert run(req("POST", f"/api/casos/{cid}/servicos/{S}/avancar", a, {"concluir": True})).json()["detail"]["codigo"] == "CS-03"
    r = run(req("POST", f"/api/casos/{cid}/servicos/{S}/avancar", a, {"conferencia_concluida": True, "concluir": True, "idempotency_key": "k2"})).json()
    assert r["etapa_atual"] == "fim" and r["concluido"]
    r = run(req("POST", f"/api/casos/{cid}/servicos/{S}/avancar", a, {"idempotency_key": "k3"})).json()
    assert r["etapa_atual"] == "fim"  # etapa não volta
    # meu-caso do consumidor é separado do caso do escritório
    assert run(req("GET", f"/api/casos/meu-caso/servicos/{S}/trilha", a)).json()["etapa_atual"] == "inicio"
    assert run(req("GET", f"/api/casos/meu-caso/servicos/{S}/trilha", b)).json()["dados_informados"] == {}


def test_protocolo_sem_canal_nao_gera(mundo):
    a, cid = mundo["a"]["tok"], mundo["cid"]
    r = run(req("POST", f"/api/casos/{cid}/servicos/isencao-ir-e-restituicao-doenca-grave/acoes", a, {"finalidade": "pedido"}))
    assert r.status_code == 409 and "Nenhum protocolo" in r.json()["detail"]["texto"] and "protocolo_recibo" not in r.text
    assert run(req("GET", f"/api/casos/{cid}/servicos/x-y/acoes/status?protocolo=123", a)).status_code == 404
    assert run(req("POST", "/api/casos/case_de_outro/servicos/x-y/acoes", a, {"finalidade": "pedido"})).json()["detail"]["codigo"] == "CS-01"


def test_lote_nao_cobra(mundo):
    r = run(req("POST", "/api/operacoes/consulta-situacao-fiscal/consumir-lote", mundo["a"]["tok"], {"tipo": "operacional_fiscal", "idempotency_key": "z"})).json()
    assert r["ok"] and r["credito_consumido"] == 0


def test_consentimento_exige_versao(mundo):
    a, cid = mundo["a"]["tok"], mundo["cid"]
    u = f"/api/casos/{cid}/servicos/isencao-ir-e-restituicao-doenca-grave/avancar"
    for v in ({}, {"consentimento_dados_sensiveis": "x"}, {"consentimento_dados_sensiveis": ""}):
        assert run(req("POST", u, a, {"dados_informados": v, "conferencia_concluida": True, "concluir": True})).json()["detail"]["codigo"] == "CS-04"
    ok = run(req("POST", u, a, {"dados_informados": {"consentimento_dados_sensiveis": "consentimento_dados_sensiveis_v1_2026-12-16"}, "conferencia_concluida": True, "concluir": True}))
    assert ok.status_code == 200 and ok.json()["concluido"]


def test_integra_na_trilha_sem_procuracao(mundo):
    a, cid = mundo["a"]["tok"], mundo["cid"]
    server.app.dependency_overrides[server.office_ctx] = lambda: {"office_id": mundo["oid"], "user_id": mundo["a"]["user_id"], "role": "proprietario", "office": {"kind": "contabil"}}
    try:
        i = run(req("GET", f"/api/casos/{cid}/servicos/consulta-situacao-fiscal/integra", a)).json()
        assert [o["servico"] for o in i["operacoes"]] == ["sitfis_protocolo", "sitfis_relatorio"] and not i["pronto"] and "vinculados" in i["falta"]
        assert run(req("POST", f"/api/casos/{cid}/servicos/consulta-situacao-fiscal/integra", a, {"servico": "pgmei_das"})).json()["detail"]["codigo"] == "IC-04"
        r = run(req("POST", f"/api/casos/{cid}/servicos/consulta-situacao-fiscal/integra", a, {"servico": "sitfis_protocolo"}))
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "IC-12"
        assert run(req("GET", "/api/casos/case_outro/servicos/consulta-situacao-fiscal/integra", a)).status_code == 404
    finally:
        server.app.dependency_overrides.pop(server.office_ctx, None)
