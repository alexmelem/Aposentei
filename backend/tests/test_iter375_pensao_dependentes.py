# Iter375: pensão por morte com dependentes (cota por dependente, duração) e relatório PDF da pensão
import os

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


@pytest.fixture(scope="module")
def ctx():
    r = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("login falhou")
    H = {"Authorization": f"Bearer {r.json()['session_token']}"}
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_i375 Pensao"}, timeout=30).json()["client_id"]
    cid = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i375 Pensao"}, timeout=30).json()["case_id"]
    requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json={"modo": "periodos", "tempo_direto_dias": 0, "nascimento": "1960-03-10", "sexo": "M", "deficiencia_alvo": "",
                 "periodos": [{"pid": "p1", "inicio": "1990-01-01", "fim": "2023-12-31", "empresa": "TEST Alfa", "tipo": "comum"}]})
    itens = [{"sid": f"s{a}{m:02d}", "competencia": f"{m:02d}/{a}", "valor": 3000 + (a - 2015) * 100, "empresa": "TEST Alfa"} for a in range(2015, 2024) for m in range(1, 13)]
    requests.put(f"{API}/casos/{cid}/salarios", headers=H, timeout=60, json={"regra": "ec103", "itens": itens})
    yield {"H": H, "caso": cid, "cli": cli}
    db.casos_periodos.delete_many({"caso_id": cid})
    db.casos_salarios.delete_many({"caso_id": cid})
    db.office_cases.delete_one({"case_id": cid})
    db.office_clients.delete_one({"client_id": cli})


def put_pen(c, **kw):
    body = {"ativo": True, "obito": "2024-01-15", "nome": "TEST João", "aposentado": False, "valor_aposentadoria": 0, "acidente_trabalho": False, "dependentes": []}
    body.update(kw)
    return requests.put(f"{API}/casos/{c['caso']}/periodos/pensao", headers=c["H"], json=body, timeout=30)


def pen_item(c):
    r = requests.get(f"{API}/casos/{c['caso']}/salarios", headers=c["H"], timeout=60)
    assert r.status_code == 200, r.text[:300]
    return next((x for x in r.json()["beneficios"].get("outros") or [] if x.get("instituidor")), None)


DEPS = [{"nome": "TEST Maria", "parentesco": "conjuge", "nascimento": "1985-06-01", "uniao_anos": 10},
        {"nome": "TEST Ana", "parentesco": "filho", "nascimento": "2010-04-20", "uniao_anos": 0},
        {"nome": "TEST Pedro", "parentesco": "filho_invalido", "nascimento": "1995-01-01", "uniao_anos": 0}]


class TestPensaoDependentes:
    def test_put_and_persist(self, ctx):
        r = put_pen(ctx, dependentes=DEPS)
        assert r.status_code == 200, r.text[:300]
        pn = r.json().get("pensao") or {}
        assert len(pn.get("dependentes") or []) == 3

    def test_por_dependente_split_and_duration(self, ctx):
        put_pen(ctx, dependentes=DEPS)
        pi = pen_item(ctx)
        assert pi and pi["cumpre"] is True
        pd = pi["por_dependente"]
        assert len(pd) == 3
        assert abs(sum(x["cota"] for x in pd) - pi["valor"]) < 0.05
        assert len({x["cota"] for x in pd}) == 1
        assert "80%" in pi["fundamento"]  # 50% + 3*10%
        assert pd[0]["idade_obito"] == 38 and pd[0]["duracao"].startswith("15 anos")
        assert pd[1]["duracao"] == "até 20/04/2031 (21 anos)"
        assert "invalidez" in pd[2]["duracao"]
        print(pi["valor"], pd)

    def test_conjuge_age_brackets(self, ctx):
        casos = [("2003-01-01", "3 anos"), ("1999-01-01", "6 anos"), ("1994-01-01", "10 anos"), ("1990-01-01", "15 anos"), ("1981-01-01", "20 anos"), ("1970-01-01", "vitalícia")]
        put_pen(ctx, dependentes=[{"nome": f"TEST c{i}", "parentesco": "conjuge", "nascimento": n, "uniao_anos": 5} for i, (n, _) in enumerate(casos)])
        pd = pen_item(ctx)["por_dependente"]
        for (n, exp), x in zip(casos, pd):
            assert x["duracao"].startswith(exp), (n, x)

    def test_conjuge_short_union_4_months(self, ctx):
        put_pen(ctx, dependentes=[{"nome": "TEST c", "parentesco": "conjuge", "nascimento": "1970-01-01", "uniao_anos": 1}])
        assert pen_item(ctx)["por_dependente"][0]["duracao"].startswith("4 meses")
        put_pen(ctx, acidente_trabalho=True, dependentes=[{"nome": "TEST c", "parentesco": "conjuge", "nascimento": "1970-01-01", "uniao_anos": 1}])
        assert pen_item(ctx)["por_dependente"][0]["duracao"] == "vitalícia"

    def test_aposentado_counts_18_contrib(self, ctx):
        # salários apagados -> sem contribuições; aposentado deve contar >= 18
        put_pen(ctx, obito="1989-06-01", aposentado=True, valor_aposentadoria=2500, dependentes=[{"nome": "TEST c", "parentesco": "conjuge", "nascimento": "1940-01-01", "uniao_anos": 30}])
        pi = pen_item(ctx)
        assert pi["por_dependente"][0]["duracao"] == "vitalícia", pi["por_dependente"]

    def test_filho_over_21_no_right(self, ctx):
        put_pen(ctx, dependentes=[{"nome": "TEST f", "parentesco": "filho", "nascimento": "1990-01-01", "uniao_anos": 0}])
        assert "não tem direito" in pen_item(ctx)["por_dependente"][0]["duracao"]

    def test_filho_born_feb29(self, ctx):
        r = put_pen(ctx, dependentes=[{"nome": "TEST f29", "parentesco": "filho", "nascimento": "2008-02-29", "uniao_anos": 0}])
        assert r.status_code == 200
        r = requests.get(f"{API}/casos/{ctx['caso']}/salarios", headers=ctx["H"], timeout=60)
        assert r.status_code == 200, f"GET salarios {r.status_code}: {r.text[:200]}"

    def test_invalid_parentesco_422(self, ctx):
        assert put_pen(ctx, dependentes=[{"nome": "x", "parentesco": "primo"}]).status_code == 422

    def test_pdf_ok(self, ctx):
        put_pen(ctx, dependentes=DEPS)
        r = requests.post(f"{API}/casos/{ctx['caso']}/pensao/relatorio-link", headers=ctx["H"], timeout=30)
        assert r.status_code == 200 and r.json()["url"].startswith("/api/pensao/pdf/")
        p = requests.get(API[:-4] + r.json()["url"], timeout=60)
        assert p.status_code == 200 and p.headers["content-type"].startswith("application/pdf") and p.content[:4] == b"%PDF"

    def test_pdf_pm02_inactive(self, ctx):
        put_pen(ctx, ativo=False)
        url = requests.post(f"{API}/casos/{ctx['caso']}/pensao/relatorio-link", headers=ctx["H"], timeout=30).json()["url"]
        p = requests.get(API[:-4] + url, timeout=60)
        assert p.status_code == 422 and "PM-02" in p.text

    def test_pdf_bad_ticket_and_unauth(self, ctx):
        assert requests.get(f"{API}/pensao/pdf/abc", timeout=30).status_code == 401
        assert requests.post(f"{API}/casos/{ctx['caso']}/pensao/relatorio-link", timeout=30).status_code in (401, 403)
