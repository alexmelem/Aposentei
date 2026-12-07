"""Iter163: (1) logo do escritório no e-mail da proposta (GET /api/marca/{oid}/logo.png + _proposta_email),
(2) lembrete de proposta não aberta em 5 dias (_propostas_reenviar), (3) prazo de defesa do auto (prazos_auto + _prazos_auto_avisar),
(4) aceite da proposta pelo link (GET/POST /api/proposta/{eid}/aceite). Só dados TEST_, apagados por id. Rode com -n 0."""
import asyncio
import io
import os
import re
import sys
import uuid
from datetime import datetime, timedelta

import pytest
import requests
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
C = {"users": [], "offices": [], "rids": [], "envios": [], "prazos": []}
E = {}
PLAN = {"cliente": f"TEST_Empresario {SUF}", "objetivo": "valor", "sexo": "m", "nascimento": "10/05/1975", "tempo_anos": "20", "tempo_meses": "0",
        "media_atual": "4000", "valor_desejado": "4500", "forma": "pro_labore", "contribuicao_atual": "3000", "simples": "sim"}
AUTO = {"contribuinte": f"TEST_Empresa {SUF} Ltda", "cnpj": "11.222.333/0001-81", "descricao": "falta de recolhimento de contribuição patronal",
        "valor_principal": "100000", "multa": "75000", "juros": "20000", "tipo_multa": "oficio", "competencia_inicial": "01/2019",
        "competencia_final": "12/2022", "houve_pagamento": "nao", "erros": "aviso prévio indenizado incluído na base"}


def _png() -> bytes:
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (300, 200), (200, 30, 30)).save(b, "PNG")
    return b.getvalue()


def conta(nome):
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it163_{nome}_{SUF}@example.com", "password": "Teste123!", "name": f"TEST It163 {nome}", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    C["users"].append(j["user"]["user_id"])
    return j["user"]["user_id"], {"Authorization": f"Bearer {j['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    for k in ("logo", "semlogo"):
        uid, h = conta(f"dono_{k}")
        r = requests.post(f"{BASE}/offices", json={"name": f"TEST It163 {k} {SUF}", "kind": "contabil"}, headers=h, timeout=30)
        assert r.status_code == 200, r.text
        oid = r.json()["office_id"]
        C["offices"].append(oid)
        E[k] = (h, oid, uid)
        DB.credit_grants.insert_one({"grant_id": f"gr_test_{oid}", "office_id": oid, "tipo": "avulso", "prioridade": 2, "concedido": 100, "bonus": 0, "quantidade": 100,
                                     "valor_pago": 0.0, "origem": "TEST_it163", "ativo": True, "expira_em": None, "paid_at": datetime.utcnow(), "at": datetime.utcnow()})
    yield
    DB.prazos_auto.delete_many({"office_id": {"$in": C["offices"]}})
    DB.propostas_envios.delete_many({"envio_id": {"$in": C["envios"]}})
    for oid in C["offices"]:
        DB.propostas_envios.delete_many({"office_id": oid})
        DB.lembretes_planejamento.delete_many({"office_id": oid})
        DB.motor_resultados.delete_many({"office_id": oid})
        for c in ("assento_presenca", "offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "office_invites"):
            DB[c].delete_many({"office_id": oid})
    for uid in C["users"]:
        for c in ("servico_pedidos", "user_sessions", "notifications", "motor_resultados", "lembretes_planejamento"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


def _motor(k, slug, dados):
    h = E[k][0]
    requests.post(f"{BASE}/espaco/servico/{slug}/usar", json={"key": f"test_{SUF}_{k}_{slug}"}, headers=h, timeout=30)
    r = requests.post(f"{BASE}/office/motores/{slug}", json={"dados": dados}, headers=h, timeout=90)
    assert r.status_code == 200, f"{slug}: {r.status_code} {r.text[:300]}"
    C["rids"].append(r.json()["rid"])
    return r.json()


def _marca(k, on):
    DB.subscriptions.update_one({"office_id": E[k][1]}, {"$set": {"marca_propria": on}}, upsert=True)


def _run(coro_fn):
    import server as S

    async def run():
        S.db = S.AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        return await coro_fn(S)
    return asyncio.run(run())


def _env(k, rid, dias, **extra):
    eid = f"pe_test{SUF}{uuid.uuid4().hex[:6]}"
    doc = {"envio_id": eid, "rid": rid, "office_id": E[k][1], "por": E[k][2], "email": f"test_it163_{eid}@example.com", "cliente": PLAN["cliente"],
           "status": "enviado", "enviado_em": datetime.utcnow() - timedelta(days=dias), "aberturas": [], "lembrete_em": None, "aceite": None, **extra}
    DB.propostas_envios.insert_one(dict(doc))
    C["envios"].append(eid)
    return doc


# ---- (1) logo público do escritório
def test_logo_publico():
    import server as S
    h, oid, _ = E["logo"]
    r = requests.post(f"{BASE}/office/marca/logo", files={"file": ("logo.png", _png(), "image/png")}, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    k = S._logo_k(oid)
    _marca("logo", False)
    assert requests.get(f"{BASE}/marca/{oid}/logo.png", params={"k": k}, timeout=30).status_code == 404  # sem marca própria
    _marca("logo", True)
    r = requests.get(f"{BASE}/marca/{oid}/logo.png", params={"k": k}, timeout=30)
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content[:8] == b"\x89PNG\r\n\x1a\n", (r.status_code, r.headers)
    from PIL import Image
    assert max(Image.open(io.BytesIO(r.content)).size) <= 160
    assert requests.get(f"{BASE}/marca/{oid}/logo.png", params={"k": "errado"}, timeout=30).status_code == 404
    assert requests.get(f"{BASE}/marca/{oid}/logo.png", timeout=30).status_code == 404
    o2 = E["semlogo"][1]
    _marca("semlogo", True)
    assert requests.get(f"{BASE}/marca/{o2}/logo.png", params={"k": S._logo_k(o2)}, timeout=30).status_code == 404  # marca ativa mas sem logo


def test_proposta_email_marca(monkeypatch):
    import server as S
    E["rid_logo"] = _motor("logo", "planejamento-empresario", PLAN)["rid"]
    E["rid_semlogo"] = _motor("semlogo", "planejamento-empresario", PLAN)["rid"]
    cap = []

    async def fake(**kw):
        cap.append(kw)
        return "fake_id"
    monkeypatch.setattr(S, "send_email", fake)
    S.PUBLIC_BASE["url"] = BASE[:-4]
    e1, e2 = _env("logo", E["rid_logo"], 0), _env("semlogo", E["rid_semlogo"], 0)
    _marca("logo", True)
    _marca("semlogo", True)
    _run(lambda S: S._proposta_email(e1))
    _run(lambda S: S._proposta_email(e2))
    _marca("logo", False)
    _run(lambda S: S._proposta_email(e1))
    m1, m2, m3 = cap[0]["marca"], cap[1]["marca"], cap[2]["marca"]
    oid = E["logo"][1]
    assert m1 and m1["nome"] == f"TEST It163 logo {SUF}" and m1["logo_url"] == f"{BASE}/marca/{oid}/logo.png?k={S._logo_k(oid)}", m1
    assert m2 and m2["logo_url"] is None and m2["nome"], m2
    assert m3 is None
    assert "/aceite?k=" in cap[0]["html"] and not cap[0]["subject"].startswith("Lembrete")
    _marca("logo", True)
    # o logo do e-mail abre de fato pela URL pública
    assert requests.get(m1["logo_url"], timeout=30).status_code == 200


def test_send_email_header_img(monkeypatch):
    """send_email real monta <img src=.../api/marca/...> no cabeçalho (httpx falso, sem envio real)."""
    import server as S
    cap = {}

    class R:
        status_code = 200

        def json(self):
            return {"id": "fake"}

    class Cli:
        def __init__(self, *a, **kw): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False

        async def post(self, url, headers=None, json=None):
            cap.update(json)
            return R()
    monkeypatch.setattr(S.httpx, "AsyncClient", Cli)
    url = f"{BASE}/marca/x/logo.png?k=y"
    st = DB.app_settings.find_one({"key": "email_status"}, {"_id": 0})
    _run(lambda S: S.send_email(to="test_it163@example.com", subject="TEST", html="<p>oi</p>", force=True, marca={"nome": "TEST Escr", "cor": "#AA2200", "logo_url": url}))
    if st:  # restaura o status do e-mail
        DB.app_settings.replace_one({"key": "email_status"}, st)
    assert f"<img src='{url}'" in cap["html"] and "TEST Escr" in cap["html"] and cap["from_name"] == "TEST Escr", cap


# ---- (2) lembrete de proposta não aberta em 5 dias
def test_propostas_reenviar(monkeypatch):
    import server as S
    cap = []

    async def fake(**kw):
        cap.append(kw)
        return "fake_id"
    monkeypatch.setattr(S, "send_email", fake)
    velho = _env("logo", E["rid_logo"], 6)
    aberto = _env("logo", E["rid_logo"], 6, aberturas=[{"em": datetime.utcnow() - timedelta(days=4), "ip": "1.1.1.1"}])
    recente = _env("logo", E["rid_logo"], 2)
    _run(lambda S: S._propostas_reenviar())
    _run(lambda S: S._propostas_reenviar())
    meus = [c for c in cap if c["to"] in (velho["email"], aberto["email"], recente["email"])]
    assert len(meus) == 1 and meus[0]["to"] == velho["email"], [c["to"] for c in meus]
    assert meus[0]["subject"].startswith("Lembrete:") and "ainda não foi aberta" in meus[0]["html"], meus[0]["subject"]
    v = DB.propostas_envios.find_one({"envio_id": velho["envio_id"]})
    assert v["lembrete_em"] and v["lembrete_status"] == "enviado"
    for x in (aberto, recente):
        assert DB.propostas_envios.find_one({"envio_id": x["envio_id"]})["lembrete_em"] is None
    E["env_lembrete"] = velho["envio_id"]


# ---- (3) prazo da defesa do auto
def test_prazos_auto(monkeypatch):
    import server as S
    hoje = datetime.now(S.TZ).date()
    h, oid, uid = E["logo"]
    n1, n2 = f"TEST_{SUF}/2026-01", f"TEST_{SUF}/2026-02"
    _motor("logo", "mapa-auto-infracao", {**AUTO, "numero": n1, "data_ciencia": (hoje - timedelta(days=22)).strftime("%d/%m/%Y")})
    _motor("logo", "mapa-auto-infracao", {**AUTO, "numero": n2, "data_ciencia": (hoje - timedelta(days=5)).strftime("%d/%m/%Y")})
    p1 = DB.prazos_auto.find_one({"office_id": oid, "numero": n1})
    p2 = DB.prazos_auto.find_one({"office_id": oid, "numero": n2})
    assert p1 and p1["prazo"] == (hoje + timedelta(days=8)).isoformat() and p1["avisos"] == [] and p1["user_id"] == uid, p1
    assert p2 and p2["prazo"] == (hoje + timedelta(days=25)).isoformat(), p2
    cap = []

    async def fake(**kw):
        cap.append(kw)
        return "fake_id"
    monkeypatch.setattr(S, "send_email", fake)
    _run(lambda S: S._prazos_auto_avisar())
    _run(lambda S: S._prazos_auto_avisar())
    ns = list(DB.notifications.find({"user_id": uid, "title": "Prazo da defesa do auto"}))
    assert len(ns) == 1 and n1 in ns[0]["body"] and "Faltam 8 dia(s)" in ns[0]["body"] and ns[0]["kind"] == "prazo", ns
    assert DB.prazos_auto.find_one({"office_id": oid, "numero": n1})["avisos"] == [10]
    assert DB.prazos_auto.find_one({"office_id": oid, "numero": n2})["avisos"] == []
    # faltam 2 dias → marco 3, uma vez só
    DB.prazos_auto.update_one({"office_id": oid, "numero": n1}, {"$set": {"prazo": (hoje + timedelta(days=2)).isoformat()}})
    _run(lambda S: S._prazos_auto_avisar())
    _run(lambda S: S._prazos_auto_avisar())
    ns = list(DB.notifications.find({"user_id": uid, "title": "Prazo da defesa do auto"}).sort([("created_at", 1), ("_id", 1)]))
    assert len(ns) == 2 and "Faltam 2 dia(s)" in ns[1]["body"], [n["body"] for n in ns]
    assert DB.prazos_auto.find_one({"office_id": oid, "numero": n1})["avisos"] == [10, 3]
    assert DB.prazos_auto.find_one({"office_id": oid, "numero": n2})["avisos"] == []
    assert sum(1 for c in cap if c["to"] == f"test_it163_dono_logo_{SUF}@example.com") == 2


def test_prazos_auto_regerar_atualiza():
    """Gerar de novo o mesmo auto com outra ciência atualiza o prazo (upsert por office+numero)."""
    import server as S
    hoje = datetime.now(S.TZ).date()
    oid = E["logo"][1]
    n1 = f"TEST_{SUF}/2026-01"
    _motor("logo", "mapa-auto-infracao", {**AUTO, "numero": n1, "data_ciencia": (hoje - timedelta(days=1)).strftime("%d/%m/%Y")})
    docs = list(DB.prazos_auto.find({"office_id": oid, "numero": n1}))
    assert len(docs) == 1 and docs[0]["prazo"] == (hoje + timedelta(days=29)).isoformat(), docs
    assert docs[0]["avisos"] == [], f"prazo mudou mas avisos antigos ficaram {docs[0]['avisos']}: o novo prazo nunca será avisado"


# ---- (4) aceite pelo link
def test_aceite_fluxo():
    import server as S
    h, oid, uid = E["logo"]
    r = requests.post(f"{BASE}/office/motores/propostas/enviar", json={"envios": [{"rid": E["rid_logo"], "email": "delivered@resend.dev"}]}, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    res = r.json()["resultados"][0]
    C["envios"].append(res["envio_id"])
    assert res["ok"], res
    eid = res["envio_id"]
    k = S._proposta_k(eid)
    url = f"{BASE}/proposta/{eid}/aceite"
    assert requests.get(url, params={"k": "x"}, timeout=30).status_code == 404
    assert requests.post(url, params={"k": "x"}, data={"nome": "TEST Fulano", "li": "1"}, timeout=30).status_code == 404
    g = requests.get(url, params={"k": k}, timeout=30)
    assert g.status_code == 200 and "text/html" in g.headers["content-type"]
    assert "name='nome'" in g.text and "Li a proposta" in g.text and "<button" in g.text and f"TEST It163 logo {SUF}" in g.text, g.text[:500]
    for data in ({"nome": "", "li": "1"}, {"nome": "TEST Fulano", "li": ""}, {"nome": "ab", "li": "1"}):
        p = requests.post(url, params={"k": k}, data=data, timeout=30)
        assert p.status_code == 200 and "Informe o seu nome" in p.text, p.text[:300]
        assert DB.propostas_envios.find_one({"envio_id": eid})["aceite"] is None
    p = requests.post(url, params={"k": k}, data={"nome": "TEST Fulano  da Silva", "li": "1"}, headers={"User-Agent": "TEST-UA/1.0"}, timeout=60)
    assert p.status_code == 200 and "Aceite registrado" in p.text and "TEST Fulano da Silva" in p.text, p.text[:400]
    e = DB.propostas_envios.find_one({"envio_id": eid})
    a = e["aceite"]
    assert e["status"] == "aceita" and a["nome"] == "TEST Fulano da Silva" and a["em"] and a["ip"] and a["navegador"] == "TEST-UA/1.0", a
    assert re.fullmatch(r"[0-9a-f]{64}", a["pdf_sha256"])
    ns = list(DB.notifications.find({"user_id": uid, "title": "Proposta aceita"}))
    assert len(ns) == 1 and "TEST Fulano da Silva" in ns[0]["body"], ns
    p2 = requests.post(url, params={"k": k}, data={"nome": "TEST Outro Nome", "li": "1"}, timeout=60)
    print("segundo POST:", p2.status_code, re.sub("<[^>]+>", " ", p2.text)[-250:])
    e2 = DB.propostas_envios.find_one({"envio_id": eid})
    assert e2["aceite"]["nome"] == "TEST Fulano da Silva" and e2["aceite"]["em"] == a["em"]
    assert DB.notifications.count_documents({"user_id": uid, "title": "Proposta aceita"}) == 1
    g2 = requests.get(url, params={"k": k}, timeout=30)
    assert "já foi aceita" in g2.text and "name='nome'" not in g2.text
    E["aceite_segundo_post"] = p2.text
    # lista do escritório
    j = requests.get(f"{BASE}/office/motores/propostas", headers=h, timeout=30).json()
    env = {x["envio_id"]: x for x in j["envios"]}
    assert env[eid]["aceite_nome"] == "TEST Fulano da Silva" and env[eid]["aceite_em"] and env[eid]["status"] == "aceita", env[eid]
    assert "lembrete_em" in env[eid] and env[E["env_lembrete"]]["lembrete_em"], env[E["env_lembrete"]]
    assert "_id" not in env[eid] and "aceite" not in env[eid]


def test_aceite_segundo_post_mensagem():
    """Segundo aceite não deveria dizer 'Aceite registrado' com nova data/nome (não grava, mas a página engana)."""
    t = E.get("aceite_segundo_post", "")
    assert "TEST Outro Nome" not in t, "segundo POST mostra 'Aceite registrado. Obrigado, TEST Outro Nome' embora não tenha gravado"
