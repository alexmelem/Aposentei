"""Iter161: (1) lembrete da portaria (unidade), (2) PDF 'Proposta de planejamento' com marca do escritório,
(3) mapa-auto-infracao com minuta de defesa, (4) revisão anual (lembretes_planejamento + _planejamentos_vencidos).
Só dados TEST_, apagados por id. Rode com -n 0."""
import asyncio
import io
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
C = {"users": [], "offices": [], "rids": [], "pedidos": [], "settings": []}
E = {}
PLAN = {"objetivo": "valor", "sexo": "m", "nascimento": "10/05/1975", "tempo_anos": "20", "tempo_meses": "0", "media_atual": "4000",
        "valor_desejado": "4500", "forma": "pro_labore", "contribuicao_atual": "3000", "simples": "sim"}
AUTO = {"contribuinte": f"TEST_Empresa {SUF} Ltda", "cnpj": "11.222.333/0001-81", "numero": "TEST_10166.000000/2026-01", "data_ciencia": "01/12/2026",
        "descricao": "falta de recolhimento de contribuição patronal", "valor_principal": "100000", "multa": "75000", "juros": "20000", "tipo_multa": "oficio",
        "competencia_inicial": "01/2019", "competencia_final": "12/2022", "houve_pagamento": "nao",
        "erros": "aviso prévio indenizado incluído na base\n- PLR paga conforme a Lei 10.101 cobrada como salário\n\n• trabalhador já desligado em 2021 cobrado em 2022"}


def _pdf_text(b: bytes) -> str:
    from pypdf import PdfReader
    return " ".join(" ".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(b)).pages).split())


def conta(nome):
    # /auth/signup saiu do app: o tests/conftest.py converte em "Criar meu acesso" (CPF + PIN)
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it161_{nome}_{SUF}@exemplo.com", "password": "Teste123!", "name": f"TEST It161 {nome}", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    C["users"].append(j["user"]["user_id"])
    return j["user"]["user_id"], {"Authorization": f"Bearer {j['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{BASE}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"}, timeout=30)
    assert r.status_code == 200, r.text
    E["adm"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    E["adm_uid"] = r.json()["user"]["user_id"]
    for k in ("contabil", "escritorio", "empresa"):
        uid, h = conta(f"dono_{k}")
        body = {"name": f"TEST It161 {k} {SUF}", "kind": k, **({"cnpj": "11222333000181"} if k == "empresa" else {})}
        r = requests.post(f"{BASE}/offices", json=body, headers=h, timeout=30)
        assert r.status_code == 200, r.text
        oid = r.json()["office_id"]
        C["offices"].append(oid)
        E[k] = (h, oid, uid)
        DB.credit_grants.insert_one({"grant_id": f"gr_test_{oid}", "office_id": oid, "tipo": "avulso", "prioridade": 2, "concedido": 100, "bonus": 0, "quantidade": 100,
                                     "valor_pago": 0.0, "origem": "TEST_it161", "ativo": True, "expira_em": None, "paid_at": datetime.utcnow(), "at": datetime.utcnow()})
    p = requests.post(f"{BASE}/servicos/planejamento-empresario/pedido", json={"forma": "PIX"}, headers=E["adm"], timeout=30)
    assert p.status_code == 200, p.text
    if p.json().get("pedido_id"):
        C["pedidos"].append(p.json()["pedido_id"])
    yield
    DB.lembretes_planejamento.delete_many({"rid": {"$in": C["rids"]}})
    DB.motor_resultados.delete_many({"rid": {"$in": C["rids"]}})
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": C["pedidos"]}})
    DB.app_settings.delete_many({"key": {"$in": C["settings"]}})
    for oid in C["offices"]:
        DB.lembretes_planejamento.delete_many({"office_id": oid})
        DB.prazos_auto.delete_many({"office_id": oid})
        DB.motor_resultados.delete_many({"office_id": oid})
        for c in ("assento_presenca", "offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "office_invites"):
            DB[c].delete_many({"office_id": oid})
    for uid in C["users"]:
        for c in ("servico_pedidos", "user_sessions", "notifications", "motor_resultados", "lembretes_planejamento"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


def _office_motor(kind, slug, dados):
    h, oid, _ = E[kind]
    requests.post(f"{BASE}/espaco/servico/{slug}/usar", json={"key": f"test_{SUF}_{slug}"}, headers=h, timeout=30)
    r = requests.post(f"{BASE}/office/motores/{slug}", json={"dados": dados}, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    j = r.json()
    C["rids"].append(j["rid"])
    return j


# ---- (1) portaria: GET admin traz falta_ano_atual e ano
def test_admin_portarias_falta_ano():
    d = requests.get(f"{BASE}/admin/portarias", headers=E["adm"], timeout=30).json()
    assert isinstance(d.get("falta_ano_atual"), bool) and d.get("ano") == datetime.now().year, d.get("ano")
    tem = any(t["inicio"].startswith(f"{d['ano']}-") for t in d["tabelas"])
    assert d["falta_ano_atual"] == (not tem)


# ---- (1) unidade: _portaria_lembrete com data/tabelas simuladas
def test_portaria_lembrete_unidade(monkeypatch):
    import server as S
    calls = []

    async def fake_admin(subj, lines):
        calls.append(subj)

    class FakeDT(datetime):
        DIA = datetime(2031, 1, 15, 10, 0)

        @classmethod
        def now(cls, tz=None):
            return cls.DIA.replace(tzinfo=tz) if tz else cls.DIA

    monkeypatch.setattr(S, "_notify_admin", fake_admin)
    monkeypatch.setattr(S, "datetime", FakeDT)
    k = "portaria_lembrete_2031"
    C["settings"].append(k)
    DB.app_settings.delete_one({"key": k})

    async def run():
        S.db = S.AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        await S._portaria_lembrete()
        await S._portaria_lembrete()  # 2ª vez na mesma semana: não avisa
        assert len(calls) == 1, calls
        assert "2031" in calls[0]
        DB.app_settings.update_one({"key": k}, {"$set": {"em": datetime.now(timezone.utc) - timedelta(days=8)}})
        await S._portaria_lembrete()  # passou uma semana: avisa de novo
        assert len(calls) == 2, calls
        DB.app_settings.delete_one({"key": k})
        FakeDT.DIA = datetime(2031, 4, 2, 10, 0)  # abril: não avisa
        await S._portaria_lembrete()
        assert len(calls) == 2, calls
        FakeDT.DIA = datetime(2031, 2, 2, 10, 0)  # com a tabela do ano: não avisa
        orig = S._mot.tabelas
        monkeypatch.setattr(S._mot, "tabelas", lambda: orig() + [{"inicio": "2031-01", "tipo": "x", "faixas": [], "teto": 1, "sm": 1, "norma": "TEST"}])
        await S._portaria_lembrete()
        assert len(calls) == 2, calls
        assert not DB.app_settings.find_one({"key": k})
    asyncio.run(run())


# ---- (2) PDF proposta do escritório com/sem marca própria; consumidor normal
def test_pdf_proposta_sem_marca():
    j = _office_motor("contabil", "planejamento-empresario", {**PLAN, "cliente": f"TEST_Joao {SUF}"})
    E["plan_ct"] = j
    p = requests.get(f"{BASE}/office/motores/resultado/{j['rid']}/pdf", headers=E["contabil"][0], timeout=60)
    assert p.status_code == 200 and p.content[:4] == b"%PDF"
    t = _pdf_text(p.content)
    E["pdf_sem"] = t
    assert "Proposta de planejamento previdenciário" in t and f"TEST_Joao {SUF}" in t, t[:400]
    assert f"Proposta preparada por TEST It161 contabil {SUF} para TEST_Joao {SUF}" in t, t[:600]


def test_pdf_proposta_titulo_exato():
    # pedido: título 'Proposta de planejamento previdenciário — {cliente}'
    assert f"Proposta de planejamento previdenciário — TEST_Joao {SUF}" in E["pdf_sem"], E["pdf_sem"][:300]


def test_pdf_proposta_com_marca():
    h, oid, _ = E["escritorio"]
    DB.offices.update_one({"office_id": oid}, {"$set": {"brand_color": "#123456"}})
    DB.subscriptions.update_one({"office_id": oid}, {"$set": {"marca_propria": True}}, upsert=True)
    j = _office_motor("escritorio", "planejamento-empresario", {**PLAN, "cliente": f"TEST_Ana {SUF}"})
    p = requests.get(f"{BASE}/office/motores/resultado/{j['rid']}/pdf", headers=h, timeout=60)
    assert p.status_code == 200
    t = _pdf_text(p.content)
    assert f"Proposta preparada por TEST It161 escritorio {SUF} para TEST_Ana {SUF}" in t
    from pypdf import PdfReader
    raw = b"".join(pg.get_contents().get_data() for pg in PdfReader(io.BytesIO(p.content)).pages if pg.get_contents() is not None)
    import re as _re
    assert b".070588 .203922 .337255" in raw or b"0.070588 0.203922 0.337255" in raw, "cor da marca (#123456) não aparece no PDF"
    # sem marca: cabeçalho não tem o nome do escritório antes do título (marca do app)
    assert not E["pdf_sem"].startswith(f"TEST It161 contabil {SUF}")
    assert t.startswith(f"TEST It161 escritorio {SUF}") or f"TEST It161 escritorio {SUF}" in t[:200], t[:200]


def test_pdf_consumidor_normal():
    r = requests.post(f"{BASE}/motores/planejamento-empresario", json={"dados": {**PLAN, "cliente": f"TEST_Cons {SUF}"}}, headers=E["adm"], timeout=60)
    assert r.status_code == 200, r.text
    j = r.json()
    C["rids"].append(j["rid"])
    E["plan_cons"] = j
    p = requests.get(f"{BASE}/motores/resultado/{j['rid']}/pdf", headers=E["adm"], timeout=60)
    assert p.status_code == 200
    t = _pdf_text(p.content)
    assert "Proposta preparada" not in t
    assert "Proposta de planejamento" not in t and "Planejamento previdenciário do empresário" in t, t[:250]  # consumidor: PDF normal


def test_esquema_planejamento_cliente():
    r = requests.get(f"{BASE}/motores/planejamento-empresario/esquema", headers=E["adm"], timeout=30)
    assert r.status_code == 200
    assert any(c["id"] == "cliente" for c in r.json()["campos"])


# ---- (3) auto de infração: minuta de defesa
def test_auto_esquema_campos():
    r = requests.get(f"{BASE}/motores/mapa-auto-infracao/esquema", headers=E["adm"], timeout=30)
    cs = {c["id"]: c["tipo"] for c in r.json()["campos"]}
    assert {"contribuinte", "cnpj", "descricao", "erros"} <= set(cs) and cs["erros"] == "texto_longo"


def test_auto_minuta_com_decadencia():
    j = _office_motor("contabil", "mapa-auto-infracao", AUTO)
    E["auto"] = j
    t = j["texto"]
    assert j["titulo"] == "Leitura do auto de infração e minuta de defesa"
    assert AUTO["contribuinte"] in t and AUTO["cnpj"] in t and AUTO["numero"] in t and AUTO["descricao"] in t
    assert "1. DA DECADÊNCIA" in t and "01/2019" in t and "11/2020" in t and "12/2020" not in t.split("DA DECADÊNCIA")[1].split("\n")[0], t
    assert "2. Aviso prévio indenizado incluído na base." in t and "3. PLR paga" in t and "4. Trabalhador já desligado" in t
    assert "5. DA BASE DE CÁLCULO" in t and "6. DA MOTIVAÇÃO" in t and "7. DA MULTA" in t
    ped = t.split("II — DOS PEDIDOS")[1]
    assert "a) o reconhecimento da decadência" in ped and "b) " in ped and "c) " in ped and "d) " in ped


def test_auto_minuta_sem_decadencia_letras():
    d = {**AUTO, "competencia_inicial": "01/2024", "competencia_final": "06/2024", "erros": "", "tipo_multa": "isolada"}
    j = _office_motor("contabil", "mapa-auto-infracao", d)
    t = j["texto"]
    assert "DECADÊNCIA" not in t and "1. DA BASE DE CÁLCULO" in t and "2. DA MOTIVAÇÃO" in t and "DA MULTA" not in t
    ped = t.split("II — DOS PEDIDOS")[1]
    assert "a) a exclusão" in ped and "b) a realização" in ped and "c) a improcedência" in ped and "d) " not in ped


def test_auto_empresa():
    j = _office_motor("empresa", "mapa-auto-infracao", {**AUTO, "erros": "base com verba indenizatória"})
    assert j["titulo"] == "Leitura do auto de infração e minuta de defesa" and "2. Base com verba indenizatória." in j["texto"]


def test_auto_pdf_inclui_texto():
    p = requests.get(f"{BASE}/office/motores/resultado/{E['auto']['rid']}/pdf", headers=E["contabil"][0], timeout=60)
    assert p.status_code == 200
    t = _pdf_text(p.content)
    assert "IMPUGNAÇÃO" in t and "DA DECADÊNCIA" in t and "Leitura do auto de infração e minuta de defesa" in t


# ---- (4) revisão anual
def test_lembrete_criado_office_e_consumidor():
    for j, uid, oid, cli in ((E["plan_ct"], E["contabil"][2], E["contabil"][1], f"TEST_Joao {SUF}"), (E["plan_cons"], E["adm_uid"], None, f"TEST_Cons {SUF}")):
        assert j.get("lembrete") and any(a["texto"].startswith("Lembrete agendado") for a in j["achados"]), j.get("lembrete")
        l = DB.lembretes_planejamento.find_one({"user_id": uid, "office_id": oid, "cliente": cli})
        assert l and l["rid"] == j["rid"] and l["avisado"] is False
        prox = l["proximo"].replace(tzinfo=timezone.utc) if l["proximo"].tzinfo is None else l["proximo"]
        assert abs((prox - datetime.now(timezone.utc)).days - 365) <= 1
        assert (prox.astimezone(timezone(timedelta(hours=-3)))).strftime("%d/%m/%Y") == j["lembrete"]


def test_lembrete_reagenda_mesmo_cliente():
    j = _office_motor("contabil", "planejamento-empresario", {**PLAN, "cliente": f"TEST_Joao {SUF}", "valor_desejado": "4600"})
    ls = list(DB.lembretes_planejamento.find({"office_id": E["contabil"][1], "cliente": f"TEST_Joao {SUF}"}))
    assert len(ls) == 1 and ls[0]["rid"] == j["rid"]
    E["plan_ct"] = j


def test_planejamentos_vencidos_unidade(monkeypatch):
    import server as S
    uid, oid = E["contabil"][2], E["contabil"][1]
    filt = {"user_id": uid, "office_id": oid, "cliente": f"TEST_Joao {SUF}"}
    outros = DB.lembretes_planejamento.count_documents({"avisado": False, "proximo": {"$lte": datetime.utcnow()}})
    print("outros vencidos no banco:", outros)
    DB.lembretes_planejamento.update_one(filt, {"$set": {"proximo": datetime.utcnow() - timedelta(days=1)}})

    async def nomail(**kw):
        return None
    monkeypatch.setattr(S, "send_email", nomail)

    async def run():
        S.db = S.AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        await S._planejamentos_vencidos()
        await S._planejamentos_vencidos()
    asyncio.run(run())
    l = DB.lembretes_planejamento.find_one(filt)
    assert l["avisado"] is True and l.get("avisado_em")
    ns = list(DB.notifications.find({"user_id": uid, "title": "Hora de refazer o planejamento"}))
    assert len(ns) == 1, ns
    assert f"TEST_Joao {SUF}" in ns[0]["body"] and ns[0]["kind"] == "lembrete"


def test_futuro_nao_avisa():
    l = DB.lembretes_planejamento.find_one({"user_id": E["adm_uid"], "cliente": f"TEST_Cons {SUF}"})
    assert l["avisado"] is False
    assert not DB.notifications.find_one({"user_id": E["adm_uid"], "title": "Hora de refazer o planejamento", "body": {"$regex": f"TEST_Cons {SUF}"}})
