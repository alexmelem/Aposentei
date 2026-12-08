"""Iter190: 'Passo a passo de aplicação' em todos os relatórios.
- _plano_conf (plano da IA ou montado dos itens não cumpridos + 3 passos finais) e GET /api/credits devolve plano_acao
- PDFs (_conference_pdf, _motor_pdf, ppp_pdf, revisao_pdf, pagamentos_pdf, _motor_res_pdf) contêm o passo a passo
- motores._res com roteiro vazio -> 3 passos padrão; todos os motores via /api/motores (admin) devolvem roteiro >= 1
Cria só dados TEST_ e apaga por id. Rode com -n 0."""
import asyncio
import io
import os
import sys
import uuid
from datetime import datetime, timezone, date

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
sys.path.insert(0, "/app/backend")
sys.path.insert(0, "/app/backend/tests")
from pymongo import MongoClient  # noqa: E402
from pypdf import PdfReader  # noqa: E402
import motores as M  # noqa: E402
import server as S  # noqa: E402
from test_iter159_planejamento_portaria_base_legal import DADOS  # noqa: E402

BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
C = {"rids": [], "conf_ids": []}
E = {}


def txt(pdf: bytes) -> str:
    return " ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(pdf)).pages)


def body_of(resp) -> bytes:
    return resp.body if hasattr(resp, "body") else resp


ITENS = [{"requisito": "TEST Carência", "situacao": "Cumprido", "detalhe": "ok"},
         {"requisito": "TEST Tempo especial", "situacao": "Não cumprido", "como_corrigir": "Pedir PPP corrigido à empresa",
          "documentos": [{"tipo": "ppp", "descricao": "PPP da empresa X", "done": False}]},
         {"requisito": "TEST Vínculo sem data", "situacao": "Não cumprido", "consequencia": "vínculo não conta"}]


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    assert r.status_code == 200, r.text
    E["adm"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    E["adm_uid"] = r.json()["user"]["user_id"]
    r = requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    E["cli"] = {"Authorization": f"Bearer {j.get('session_token') or j.get('token')}"}
    E["cli_uid"] = (j.get("user") or {}).get("user_id")
    yield
    DB.motor_resultados.delete_many({"rid": {"$in": C["rids"]}})
    DB.lembretes_planejamento.delete_many({"rid": {"$in": C["rids"]}})
    DB.conferences.delete_many({"conf_id": {"$in": C["conf_ids"]}})


# ---- _plano_conf
def test_plano_conf_usa_plano_ia():
    p = [{"passo": "TEST passo IA", "onde": "Meu INSS"}]
    assert S._plano_conf({"plano_acao": p, "itens": ITENS}) == p


def test_plano_conf_monta_de_itens():
    p = S._plano_conf({"itens": ITENS})
    assert len(p) == 5, p  # 2 não cumpridos + 3 finais
    assert p[0]["passo"] == "Pedir PPP corrigido à empresa" and p[0]["onde"] == "aqui no app" and "PPP da empresa X" in p[0]["por_que"]
    assert p[1]["passo"].startswith("Resolver: TEST Vínculo") and p[1]["onde"] == "Meu INSS"
    assert "Meu INSS" in p[3]["passo"] and "30 dias" in p[4]["passo"]


def test_plano_conf_tudo_cumprido_e_limite_8():
    assert len(S._plano_conf({"itens": [ITENS[0]]})) == 3
    muitos = [{"requisito": f"TEST r{i}", "situacao": "Não cumprido"} for i in range(10)]
    assert len(S._plano_conf({"itens": muitos})) == 8


def test_credits_conferences_plano_acao():
    cid = f"conf_test_{uuid.uuid4().hex[:10]}"
    DB.conferences.insert_one({"conf_id": cid, "user_id": E["cli_uid"], "docs": ["cnis"], "status": "pronto", "created_at": datetime.now(timezone.utc),
                               "result": {"beneficio": "TEST Aposentadoria", "itens": ITENS}})
    C["conf_ids"].append(cid)
    r = requests.get(f"{BASE}/credits", headers=E["cli"], timeout=30)
    assert r.status_code == 200, r.text
    cs = r.json()["conferences"]
    mine = next(c for c in cs if c.get("conf_id") == cid)
    assert len(mine["result"]["plano_acao"]) == 5, mine["result"]
    for c in cs:  # toda conferência com itens tem plano
        if isinstance(c.get("result"), dict) and c["result"].get("itens"):
            assert c["result"].get("plano_acao"), c.get("conf_id")


# ---- PDFs
def test_conference_pdf_sem_plano():
    pdf = S._conference_pdf({"name": "TEST Cliente", "cpf": "99856982901"},
                            {"docs": ["cnis"], "created_at": datetime.now(timezone.utc), "result": {"beneficio": "TEST", "itens": ITENS}})
    t = txt(pdf)
    assert "Passo a passo de aplicação" in t and "Pedir PPP corrigido" in t, t[:800]


def test_motor_pdf_regra_por_regra():
    m = DB.conferencias_motor.find_one({"saida.resultados.0": {"$exists": True}}, {"_id": 0, "saida": 1, "docs": 1})
    if not m:
        pytest.skip("sem conferencias_motor com saida para usar como modelo")
    pdf = S._motor_pdf({"name": "TEST"}, {**m, "created_at": datetime.now(timezone.utc)})
    t = txt(pdf)
    assert "Passo a passo de aplicação" in t, t[-800:]
    # BUG conhecido: com 10+ divergências/pendências, acoes[:10] corta os 3 passos finais (Meu INSS / 30 dias)
    assert "30 dias" in t, "passos finais (Meu INSS / 30 dias) cortados por acoes[:10]"


class _Col:
    def __init__(self, doc):
        self.doc = doc

    async def find_one(self, *a, **k):
        return self.doc


class _FakeDB:
    def __init__(self, **cols):
        self.cols = cols

    def __getattr__(self, n):
        return self.cols.get(n, _Col(None))


def _run_with_fake(coro_fn, fake, monkeypatch):
    monkeypatch.setattr(S, "db", fake)

    async def _pago(*a, **k):
        return None

    async def _cfg():
        return {}
    monkeypatch.setattr(S, "_pago", _pago)
    monkeypatch.setattr(S, "_get_config", _cfg)
    return asyncio.run(coro_fn())


def test_ppp_pdf(monkeypatch):
    o = {"ppp_id": "ppp_TEST", "user_id": "u", "status": "liberado", "released_at": datetime.now(timezone.utc), "files": ["ppp.pdf"], "parecer": "TEST parecer linha 1\nlinha 2"}
    fake = _FakeDB(ppp_analyses=_Col(o), users=_Col({"name": "TEST", "cpf": "99856982901"}))
    resp = _run_with_fake(lambda: S.ppp_pdf("ppp_TEST", S._rsig("ppp", "ppp_TEST")), fake, monkeypatch)
    t = txt(body_of(resp))
    assert "PASSO A PASSO DE APLICAÇÃO" in t and "LTCAT" in t, t[-600:]


def test_revisao_pdf(monkeypatch):
    r = {"beneficio": "TEST", "dib": "01/01/2020", "resumo": "TEST resumo", "linha_juridica": "TEST linha",
         "itens": [{"hipotese": "H1", "rotulo": "Possível", "motivo": "m", "trecho": "", "faltam": [{"nome": "CTPS"}]}], "proximos": ["TEST juntar CTPS"]}
    fake = _FakeDB(revisoes_consumidor=_Col({"resultado": r}))
    resp = _run_with_fake(lambda: S.revisao_pdf({"user_id": "u", "name": "TEST"}), fake, monkeypatch)
    t = txt(body_of(resp))
    assert "PASSO A PASSO DE APLICAÇÃO" in t and "TEST juntar CTPS" in t, t[-600:]


def test_revisao_pdf_sem_proximos(monkeypatch):
    r = {"beneficio": "TEST", "dib": "", "resumo": "x", "linha_juridica": "y", "itens": []}
    fake = _FakeDB(revisoes_consumidor=_Col({"resultado": r}))
    t = txt(body_of(_run_with_fake(lambda: S.revisao_pdf({"user_id": "u", "name": "TEST"}), fake, monkeypatch)))
    assert "PASSO A PASSO DE APLICAÇÃO" in t


def test_pagamentos_pdf(monkeypatch):
    r = {"beneficio": "TEST", "periodo": "01/2026", "resumo": "TEST resumo", "achados": [{"texto": "TEST achado"}], "como_pedir": ["TEST pedir no Meu INSS"]}
    fake = _FakeDB(pagamentos_consumidor=_Col({"resultado": r}))
    t = txt(body_of(_run_with_fake(lambda: S.pagamentos_pdf({"user_id": "u", "name": "TEST"}), fake, monkeypatch)))
    assert "PASSO A PASSO DE APLICAÇÃO" in t and "TEST pedir no Meu INSS" in t, t[-600:]


@pytest.mark.parametrize("slug", ["conferencia-carta", "guia-contribuicao-atraso", "planejamento-empresario", "conferencia-evento-folha"])
def test_motor_res_pdf(slug):
    r = M.rodar(M.MOTOR_DE[slug], DADOS[slug], date(2026, 12, 10), None)
    resp = S._motor_res_pdf({"slug": slug, "resultado": r, "dados": DADOS[slug], "em": datetime.now(timezone.utc)})
    t = txt(resp.body)
    assert "Passo a passo de aplicação" in t, t[:600]


# ---- motores
def test_res_roteiro_vazio_3_padrao():
    r = M._res("TEST", [], [], [])
    assert len(r["roteiro"]) == 3 and all(p["onde"] and p["texto"] for p in r["roteiro"])
    r2 = M._res("TEST", [], [], None)
    assert len(r2["roteiro"]) == 3


@pytest.mark.parametrize("slug", list(M.MOTOR_DE))
def test_motor_api_admin_roteiro(slug):
    dados = {**DADOS[slug], **({"cliente": "TEST_it190"} if slug == "planejamento-empresario" else {})}  # lembrete com chave própria do teste
    r = requests.post(f"{BASE}/motores/{slug}", json={"dados": dados}, headers=E["adm"], timeout=60)
    assert r.status_code == 200, r.text[:300]
    j = r.json()
    if j.get("rid"):
        C["rids"].append(j["rid"])
    assert len(j["roteiro"]) >= 1 and all(p.get("texto") for p in j["roteiro"]), j["roteiro"]
