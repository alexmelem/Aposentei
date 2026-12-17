# Iter374: retest das correções da iter373 — Média cortada no óbito, melhor=None na pensão, painel com pensão, descrições do catálogo
import os
import uuid

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = BASE_URL + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def _login():
    r = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def _salarios(ini_ano, fim_ano, valor):
    return [{"sid": f"s{a}{m:02d}", "competencia": f"{m:02d}/{a}", "valor": valor + (a - ini_ano) * 10, "empresa": "TEST Beta SA"}
            for a in range(ini_ano, fim_ano + 1) for m in range(1, 13)]


def _pensao(ctx, obito, **kw):
    body = {"ativo": True, "obito": obito, "nome": "TEST_João", "aposentado": False, "valor_aposentadoria": 0, "acidente_trabalho": False, **kw}
    r = requests.put(f"{API}/casos/{ctx['cid']}/periodos/pensao", headers=ctx["H"], timeout=60, json=body)
    assert r.status_code == 200, r.text


@pytest.fixture(scope="module")
def ctx():
    H = _login()
    tag = uuid.uuid4().hex[:6]
    cli = requests.post(f"{API}/office/clients", headers=H, json={"name": f"TEST_i374 {tag}"}, timeout=30).json()["client_id"]
    cid = requests.post(f"{API}/office/cases", headers=H, json={"client_id": cli, "title": f"TEST_i374 {tag} Pensao"}, timeout=30).json()["case_id"]
    r = requests.put(f"{API}/casos/{cid}/periodos", headers=H, timeout=30, json={"modo": "periodos", "tempo_direto_dias": 0, "nascimento": "1958-05-10", "sexo": "M",
                     "deficiencia_alvo": "", "periodos": [{"pid": "m1", "inicio": "1985-01-01", "fim": "2005-12-31", "empresa": "TEST Metal Ltda", "tipo": "comum"},
                                                         {"pid": "m2", "inicio": "2006-01-01", "fim": "2022-12-31", "empresa": "TEST Beta SA", "tipo": "comum"}]})
    assert r.status_code == 200, r.text
    r = requests.put(f"{API}/casos/{cid}/salarios", headers=H, timeout=60, json={"regra": "ec103", "itens": _salarios(1995, 2022, 3000)})
    assert r.status_code == 200, r.text
    yield {"H": H, "cid": cid, "cli": cli}
    db.casos_periodos.delete_many({"caso_id": cid})
    db.casos_salarios.delete_many({"caso_id": cid})
    db.office_cases.delete_one({"case_id": cid})
    db.office_clients.delete_one({"client_id": cli})


class TestFix1MediaAteObito:
    def test_sem_pensao_media_total(self, ctx):
        s = requests.get(f"{API}/casos/{ctx['cid']}/salarios", headers=ctx["H"], timeout=60).json()
        print("sem pensao", s["resumo"]["competencias"], s["resumo"]["media"])
        assert s["resumo"]["competencias"] == 336 and len(s["itens"]) == 336
        ctx["media_total"] = s["resumo"]["media"]

    def test_pensao_corta_media(self, ctx):
        _pensao(ctx, "2015-06-15")
        s = requests.get(f"{API}/casos/{ctx['cid']}/salarios", headers=ctx["H"], timeout=60).json()
        r = s["resumo"]
        x = [y for y in s["beneficios"]["outros"] if y.get("instituidor")][0]
        print("pensao resumo", r["competencias"], r.get("com_contribuicao"), r["media"], r.get("media_100"), "| inst", x["media_instituidor"], x["salarios_instituidor"])
        assert len(s["itens"]) == 336, "tabela deve listar todos os salários"
        assert r["competencias"] == 245  # 01/1995..05/2015
        assert r["competencias"] == x["salarios_instituidor"]
        assert abs((r.get("media_100") or r["media"]) - x["media_instituidor"]) < 0.02
        assert r["media"] < ctx.get("media_total", 1e9)
        if isinstance(r.get("com_contribuicao"), int):
            assert r["com_contribuicao"] <= 246

    def test_painel_salarios_cortado(self, ctx):
        p = requests.get(f"{API}/casos/{ctx['cid']}/painel", headers=ctx["H"], timeout=60).json()
        print("painel salarios", p["salarios"], "| carencia", p["carencia"])
        assert p["salarios"]["competencias"] == 245


class TestFix2MelhorPensao:
    def test_periodos_melhor_null(self, ctx):
        _pensao(ctx, "2015-06-15")
        res = requests.get(f"{API}/casos/{ctx['cid']}/periodos", headers=ctx["H"], timeout=60).json()["resumo"]
        print("melhor", res.get("melhor"), "|", res.get("melhor_motivo"))
        assert res["melhor"] is None
        assert "pensão" in res["melhor_motivo"].lower()

    def test_painel_melhor_pensao(self, ctx):
        _pensao(ctx, "2015-06-15")
        p = requests.get(f"{API}/casos/{ctx['cid']}/painel", headers=ctx["H"], timeout=60).json()
        print("painel melhor", p["melhor"], "| quando", p["quando"])
        assert p["melhor"] and "Pensão por morte" in p["melhor"]["regra"] and p["melhor"]["valor"] > 0 and p["melhor"]["cumpre"] is True

    def test_painel_melhor_null_sem_qualidade(self, ctx):
        _pensao(ctx, "2026-11-01", nome="")
        p = requests.get(f"{API}/casos/{ctx['cid']}/painel", headers=ctx["H"], timeout=60).json()
        print("painel sem qualidade", p["melhor"], p["cumpridas"])
        assert p["melhor"] is None and p["cumpridas"] == []

    def test_desativar_volta_normal(self, ctx):
        r = requests.put(f"{API}/casos/{ctx['cid']}/periodos/pensao", headers=ctx["H"], timeout=60, json={"ativo": False})
        assert r.status_code == 200
        res = requests.get(f"{API}/casos/{ctx['cid']}/periodos", headers=ctx["H"], timeout=60).json()["resumo"]
        s = requests.get(f"{API}/casos/{ctx['cid']}/salarios", headers=ctx["H"], timeout=60).json()
        print("desativado melhor", res.get("melhor"), res.get("melhor_motivo"), s["resumo"]["competencias"])
        assert s["resumo"]["competencias"] == 336
        if res.get("melhor"):
            assert "maior RMI" in res["melhor_motivo"]


class TestCatalogoDescricoes:
    def test_descricoes(self):
        H = _login()
        ints = {i["id"]: i for i in requests.get(f"{API}/office/integracoes/catalogo", headers=H, timeout=30).json()["integracoes"]}
        ac = [s["descricao"] for s in ints["acbr"]["servicos"]]
        ic = [s["descricao"] for s in ints["integra"]["servicos"]]
        print("acbr", ac[:3], "\nintegra", ic[:3])
        assert all(" pela integração ACBr" in d and " · " in d for d in ac)
        assert all(" pela Receita" in d and " · " in d for d in ic)
        ruins = [d for d in ac + ic if "Consulta em" in d or "Consultar no" in d or "Mensagens no" in d]
        assert not ruins, ruins[:5]
