import asyncio
import uuid
from datetime import date

import httpx
import pytest

import salarios as S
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
def tok():
    asyncio.set_event_loop(asyncio.new_event_loop())
    server.app.dependency_overrides[server.get_user] = _user_falso
    uid = f"TEST_sal_{uuid.uuid4().hex[:6]}"
    t = f"tok_{uuid.uuid4().hex}"
    _TOK[t] = {"user_id": uid, "email": f"{uid}@t.com"}
    yield t
    run(server.db.casos_salarios.delete_many({"chave": f"u:{uid}"}))
    run(server.db.casos_periodos.delete_many({"chave": f"u:{uid}"}))
    server.app.dependency_overrides.pop(server.get_user, None)


def test_lote_reajuste_minimo_teto():
    out, anos = S.lote("11/2023", "02/2024", 1000, 10, True, False)
    assert [x["valor"] for x in out] == [1320.0, 1320.0, 1412.0, 1412.0]  # piso no mínimo de cada ano
    out, anos = S.lote("12/2023", "01/2024", 5000, 10, False, False)
    assert out[1]["valor"] == 5500.0 and [a["ano"] for a in anos] == [2023, 2024]
    out, _ = S.lote("01/2024", "01/2024", 9000, 0, False, True)
    assert out[0]["valor"] == S.teto((2024, 1))


def test_colar_e_erros():
    ok, erros = S.colar("01/2024; 7.786,02\n02/2024\t1500\nlixo\n3/2024 1.200,50; Empresa X")
    assert [x["valor"] for x in ok] == [7786.02, 1500.0, 1200.5] and ok[2]["empresa"] == "Empresa X" and erros == [3]


def test_soma_vinculos_teto_e_media():
    itens = [{"competencia": "03/2024", "valor": 5000, "empresa": "A"}, {"competencia": "03/2024", "valor": 5000, "empresa": "B"},
             {"competencia": "04/2024", "valor": 1000, "empresa": "A"}, {"competencia": "05/2010", "valor": 2000, "empresa": "A"}]
    r = S.resumo(itens, [], "ec103", date(2026, 12, 1))
    l = {x["competencia"]: x for x in r["linhas"]}
    assert l["03/2024"]["soma"] == 10000 and l["03/2024"]["acima"] and l["03/2024"]["restituivel"] > 0
    assert l["04/2024"]["abaixo"] and r["na_media"] == 2  # abaixo do mínimo após a reforma fica fora
    assert r["media_100"] == round((S.teto((2024, 3)) + 2000) / 2, 2)
    assert S.resumo(itens, [], "direito_adquirido", date(2026, 12, 1))["media"] == 2000


def test_desconsiderar_e_lacunas():
    pers = [{"pid": "p1", "empresa": "A", "inicio": "2024-01-01", "fim": "2024-03-31"}, {"pid": "p2", "empresa": "B", "inicio": "2024-01-01", "fim": "2024-01-31", "desconsiderar": True}]
    itens = [{"competencia": "01/2024", "valor": 2000, "empresa": "A"}, {"competencia": "01/2024", "valor": 3000, "empresa": "B"}]
    assert S.resumo(itens, pers, "ec103", date(2026, 1, 1))["linhas"][0]["soma"] == 2000
    assert [x["competencia"] for x in S.lacunas(pers, itens, date(2026, 1, 1))] == ["02/2024", "03/2024"]


def test_rotas(tok):
    u = "/api/casos/meu-caso"
    r = run(req("PUT", f"{u}/periodos", tok, {"periodos": [{"pid": "p1", "inicio": "2024-01-01", "fim": "2024-04-30", "empresa": "Alfa"}]}))
    assert r.status_code == 200
    r = run(req("POST", f"{u}/salarios/lote", tok, {"de": "01/2024", "ate": "02/2024", "valor": 3000, "empresa": "Alfa", "vinculo": "p1", "reajuste_pct": 0}))
    assert r.status_code == 200 and r.json()["lote"]["competencias"] == 2 and r.json()["lacunas"]["total"] == 2
    r = run(req("POST", f"{u}/salarios/preencher-minimo", tok))
    assert r.json()["preenchidos"] == 2 and r.json()["resumo"]["competencias"] == 4
    sid = r.json()["itens"][0]["sid"]
    r = run(req("POST", f"{u}/salarios/colar", tok, {"texto": "05/2024; 2.000,00", "empresa": "Beta"}))
    assert r.json()["colado"]["linhas"] == 1
    assert run(req("POST", f"{u}/salarios/colar", tok, {"texto": "nada"})).status_code == 422
    assert run(req("POST", f"{u}/salarios/lote", tok, {"de": "03/2024", "ate": "01/2024", "valor": 1})).status_code == 422
    r = run(req("POST", f"{u}/salarios/desconsiderar-vinculo", tok, {"sid": sid}))
    assert r.json()["resumo"]["competencias"] == 1 and r.json()["vinculos"][0]["desconsiderar"]
    assert run(req("GET", f"{u}/periodos", tok)).json()["resumo"]["tempo"]["dias"] == 0
    link = run(req("POST", f"{u}/salarios/relatorio-link", tok)).json()["url"]
    pdf = run(req("GET", link, tok))
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


def test_beneficios_e_melhor(tok):
    u = "/api/casos/meu-caso"
    run(req("PUT", f"{u}/periodos", tok, {"sexo": "M", "nascimento": "1955-01-01", "periodos": [{"pid": "p1", "inicio": "2000-01-01", "fim": "2024-12-31", "empresa": "Alfa"}]}))
    run(req("POST", f"{u}/salarios/lote", tok, {"de": "01/2000", "ate": "12/2024", "valor": 3000, "empresa": "Alfa", "vinculo": "p1"}))
    b = run(req("GET", f"{u}/salarios", tok)).json()["beneficios"]
    idade = next(x for x in b["itens"] if x["regra"].startswith("Idade urbana"))
    assert idade["cumpre"] and idade["coeficiente"] == 70.0 and b["melhor"]  # 25 anos: 60% + 2% x 5
    assert sum(1 for x in b["itens"] if x["melhor"]) == 1
    assert run(req("POST", f"{u}/salarios/importar-cnis", tok)).status_code == 404


def test_carta_ao_cliente(tok):
    link = run(req("POST", "/api/casos/meu-caso/salarios/carta-link", tok)).json()["url"]
    pdf = run(req("GET", link, tok))
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    assert run(req("GET", "/api/salarios/carta/invalido", tok)).status_code == 401


def test_painel_e_envio(tok):
    u = "/api/casos/meu-caso"
    p = run(req("GET", f"{u}/painel", tok)).json()
    assert "pedido" in p and len(p["pedido"]["passos"]) == 6 and "tempo" in p
    w = run(req("POST", f"{u}/salarios/carta-enviar", tok, {"canal": "whatsapp", "destino": "(11) 98888-7777"})).json()
    assert w["url"].startswith("https://wa.me/5511988887777?text=")
    assert run(req("POST", f"{u}/salarios/carta-enviar", tok, {"canal": "email", "destino": "nao-e-email"})).status_code == 422
