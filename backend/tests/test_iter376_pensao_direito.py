# Iter376: retest pensão por dependente — 29/02, quem tem direito (21+, classes art. 16), cota familiar só com quem tem direito, tem_direito, limite 12, PDF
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
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": "TEST_i376 Pensao"}, timeout=30).json()["client_id"]
    cid = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": "TEST_i376 Pensao"}, timeout=30).json()["case_id"]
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


def D(nome, par, nasc, uniao=0):
    return {"nome": nome, "parentesco": par, "nascimento": nasc, "uniao_anos": uniao}


class TestPensaoDireito:
    def test_feb29_child_minor(self, ctx):
        assert put_pen(ctx, dependentes=[D("TEST f29", "filho", "2008-02-29")]).status_code == 200
        pd = pen_item(ctx)["por_dependente"][0]
        assert pd["tem_direito"] is True and pd["duracao"] == "até 28/02/2029 (21 anos)", pd

    def test_feb29_child_turned21_before_obito(self, ctx):
        # nasceu 29/02/2000 -> 21 anos em 28/02/2021 < óbito 15/01/2024
        put_pen(ctx, dependentes=[D("TEST f29b", "filho", "2000-02-29"), D("TEST c", "conjuge", "1980-01-01", 10)])
        pd = pen_item(ctx)["por_dependente"]
        assert pd[0]["tem_direito"] is False and pd[0]["cota"] == 0 and "não tem direito" in pd[0]["duracao"]

    def test_feb29_irmao(self, ctx):
        put_pen(ctx, dependentes=[D("TEST i29", "irmao", "2004-02-29")])
        pd = pen_item(ctx)["por_dependente"][0]
        assert pd["tem_direito"] is True and pd["duracao"].startswith("até 28/02/2025")

    def test_filho_21_count_and_split(self, ctx):
        put_pen(ctx, dependentes=[D("TEST c", "conjuge", "1980-01-01", 10), D("TEST f old", "filho", "1995-01-01"), D("TEST f young", "filho", "2010-01-01")])
        pi = pen_item(ctx)
        pd = pi["por_dependente"]
        assert "70%" in pi["fundamento"], pi["fundamento"]  # 50% + 2*10%
        assert "(2 dependentes)" in pi["beneficio"], pi["beneficio"]
        assert [x["tem_direito"] for x in pd] == [True, False, True]
        assert pd[1]["cota"] == 0 and pd[0]["cota"] == pd[2]["cota"]
        assert abs(pd[0]["cota"] + pd[2]["cota"] - pi["valor"]) < 0.05

    def test_pais_excluded_by_conjuge(self, ctx):
        put_pen(ctx, dependentes=[D("TEST c", "conjuge", "1980-01-01", 10), D("TEST mae", "pais", "1950-01-01"), D("TEST irm", "irmao", "2012-01-01")])
        pi = pen_item(ctx)
        pd = pi["por_dependente"]
        assert [x["tem_direito"] for x in pd] == [True, False, False]
        assert "art. 16" in pd[1]["duracao"] and "art. 16" in pd[2]["duracao"]
        assert "60%" in pi["fundamento"] and abs(pd[0]["cota"] - pi["valor"]) < 0.05

    def test_irmao_excluded_by_pais(self, ctx):
        put_pen(ctx, dependentes=[D("TEST pai", "pais", "1950-01-01"), D("TEST mae", "pais", "1952-01-01"), D("TEST irm", "irmao", "2012-01-01")])
        pi = pen_item(ctx)
        pd = pi["por_dependente"]
        assert [x["tem_direito"] for x in pd] == [True, True, False]
        assert "70%" in pi["fundamento"] and pd[0]["cota"] == pd[1]["cota"] and pd[2]["cota"] == 0

    def test_irmao_alone_has_right(self, ctx):
        put_pen(ctx, dependentes=[D("TEST irm", "irmao", "2012-01-01"), D("TEST irm velho", "irmao", "1990-01-01")])
        pd = pen_item(ctx)["por_dependente"]
        assert [x["tem_direito"] for x in pd] == [True, False]

    def test_old_filho_does_not_block_pais(self, ctx):
        # filho com 21+ não tem direito -> não exclui os pais
        put_pen(ctx, dependentes=[D("TEST f old", "filho", "1990-01-01"), D("TEST mae", "pais", "1950-01-01")])
        pd = pen_item(ctx)["por_dependente"]
        assert [x["tem_direito"] for x in pd] == [False, True], pd

    def test_filho_invalido_over21_keeps_right(self, ctx):
        put_pen(ctx, dependentes=[D("TEST inv", "filho_invalido", "1980-01-01"), D("TEST mae", "pais", "1950-01-01")])
        pd = pen_item(ctx)["por_dependente"]
        assert [x["tem_direito"] for x in pd] == [True, False]

    def test_max_12_dependents(self, ctx):
        assert put_pen(ctx, dependentes=[D(f"TEST f{i}", "filho", "2010-01-01") for i in range(12)]).status_code == 200
        assert put_pen(ctx, dependentes=[D(f"TEST f{i}", "filho", "2010-01-01") for i in range(13)]).status_code == 422
        pi = pen_item(ctx)
        assert "100%" in pi["fundamento"] and len(pi["por_dependente"]) == 12

    def test_all_without_right_value(self, ctx):
        # só filho com 21+: ninguém tem direito -> reporta valor x soma das cotas
        put_pen(ctx, dependentes=[D("TEST f old", "filho", "1990-01-01")])
        pi = pen_item(ctx)
        print("ALL_NO_RIGHT", pi["valor"], pi["cumpre"], pi["beneficio"], pi["por_dependente"])
        assert pi["por_dependente"][0]["tem_direito"] is False

    def test_pdf_ok_with_exclusions(self, ctx):
        put_pen(ctx, dependentes=[D("TEST c", "conjuge", "1980-01-01", 10), D("TEST f29", "filho", "2008-02-29"), D("TEST mae", "pais", "1950-01-01")])
        r = requests.post(f"{API}/casos/{ctx['caso']}/pensao/relatorio-link", headers=ctx["H"], timeout=30)
        assert r.status_code == 200 and r.json()["url"].startswith("/api/pensao/pdf/")
        p = requests.get(API[:-4] + r.json()["url"], timeout=60)
        assert p.status_code == 200 and p.headers["content-type"].startswith("application/pdf") and p.content[:4] == b"%PDF"
        open("/tmp/i376_pensao.pdf", "wb").write(p.content)
