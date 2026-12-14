"""Iter281: painel da carteira, guia do DAS pelo WhatsApp, automações do CRM, rotina diária (guia) e fechamento mensal (relatório pelo WhatsApp)."""
import asyncio
import base64
import datetime as dt
import os
import sys
import uuid
from datetime import date

import pytest
import requests
from dotenv import load_dotenv
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
import iter169_seed as seed  # noqa: E402
import rotina_contabil as rot  # noqa: E402

COLS = ("office_obrigacoes", "office_crm_rotinas", "office_crm_tarefas", "office_crm_contatos", "office_clients", "office_crm_fechamentos",
        "integra_vinculados", "integra_contador_log", "office_wa_msgs", "office_wa_conversas", "integra_contador")
PDF = b"%PDF-1.4 TEST guia"
PDF64 = base64.b64encode(PDF).decode()
ST = {"uids": [], "oids": []}


def _office(nome):
    uid, tok = seed.criar_usuario(f"TEST_ Iter281 {nome}")
    h = {"Authorization": f"Bearer {tok}"}
    r = requests.post(f"{API}/offices", json={"name": f"TEST_ Iter281 {nome}", "kind": "contabil"}, headers=h)
    assert r.status_code in (200, 201), r.text
    oid = r.json()["office_id"]
    seed.db.offices.update_one({"office_id": oid}, {"$set": {"crm_teste_ate": dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=3)}})
    ST["uids"].append(uid)
    ST["oids"].append(oid)
    return uid, h, oid


class _Coll:
    """Restringe find() ao escritório de teste (rotinas globais não tocam dados reais)."""
    def __init__(self, real, oid):
        self._r, self._oid = real, oid

    def find(self, q=None, *a, **k):
        return self._r.find({**(q or {}), "office_id": self._oid}, *a, **k)

    def __getattr__(self, n):
        return getattr(self._r, n)


class _Db:
    def __init__(self, real, oid):
        self._r, self._oid = real, oid

    def __getattr__(self, n):
        c = getattr(self._r, n)
        return _Coll(c, self._oid) if n in ("offices", "integra_contador") else c

    def __getitem__(self, n):
        return self.__getattr__(n)


@pytest.fixture(scope="module")
def loop():
    lp = asyncio.new_event_loop()
    yield lp
    lp.close()


@pytest.fixture(scope="module")
def srv():
    import server
    return server


@pytest.fixture(scope="module")
def env():
    uid, h, oid = _office("A")
    uid_b, h_b, oid_b = _office("B")
    cids = {}
    for nome, area in (("TEST_ Alfa EmDia", "Simples Nacional"), ("TEST_ Beta Pend", "Simples Nacional"), ("TEST_ Gama Atraso", "Simples Nacional"), ("TEST_ Delta MEI", "MEI")):
        r = requests.post(f"{API}/office/crm/clientes", json={"name": nome, "etapa": "analise", "area": area}, headers=h)
        assert r.status_code in (200, 201), r.text
        cids[nome] = r.json()["client_id"]
    requests.patch(f"{API}/office/crm/clientes/{cids['TEST_ Beta Pend']}", json={"porte": "ME", "whatsapp": "(11) 98765-4321"}, headers=h)
    requests.patch(f"{API}/office/crm/clientes/{cids['TEST_ Delta MEI']}", json={"whatsapp": "(21) 99876-5432"}, headers=h)
    for nome, doc in (("TEST_ Beta Pend", "11222333000181"), ("TEST_ Delta MEI", "99888777000181"), ("TEST_ Gama Atraso", "55666777000181")):
        seed.db.integra_vinculados.insert_one({"office_id": oid, "vinc_id": f"icv_{uuid.uuid4().hex[:12]}", "nome": nome, "documento": doc, "client_id": cids[nome],
                                               "procuracao": {"status": "ativa", "ate": "2027-12-31"}, "criado_em": dt.datetime.now(dt.timezone.utc), "removido_em": None})
    r = requests.get(f"{API}/office/crm/obrigacoes?mes=2026-11", headers=h)
    assert r.status_code == 200, r.text
    rb = requests.post(f"{API}/office/crm/clientes", json={"name": "TEST_ B Cli", "etapa": "analise", "area": "Simples Nacional"}, headers=h_b)
    assert rb.status_code in (200, 201)
    jb = requests.get(f"{API}/office/crm/obrigacoes?mes=2026-11", headers=h_b).json()
    off = seed.db.offices.find_one({"office_id": oid}, {"_id": 0})
    ctx = {"office_id": oid, "office": off, "role": "proprietario", "user_id": uid, "isento": False}
    # membro não proprietário
    uid_m, tok_m = seed.criar_usuario("TEST_ Iter281 Membro")
    ST["uids"].append(uid_m)
    seed.db.office_members.insert_one({"office_id": oid, "user_id": uid_m, "email": "", "role": "contabil", "status": "ativo", "created_at": dt.datetime.now(dt.timezone.utc)})
    yield {"h": h, "oid": oid, "uid": uid, "cids": cids, "ctx": ctx, "h_b": h_b, "ob_b": jb["obrigacoes"][0]["ob_id"], "membro": {"Authorization": f"Bearer {tok_m}"}}
    for o in ST["oids"]:
        for c in COLS:
            seed.db[c].delete_many({"office_id": o})
        seed.db.notifications.delete_many({"office_id": o})
    for u in ST["uids"]:
        seed.db.notifications.delete_many({"user_id": u})
        seed.apagar(u, ST["oids"])


def _obs(env, mes="2026-11"):
    r = requests.get(f"{API}/office/crm/obrigacoes?mes={mes}", headers=env["h"])
    assert r.status_code == 200, r.text
    return r.json()


def _ob(env, nome, chave):
    return next(o for o in _obs(env)["obrigacoes"] if o["client_id"] == env["cids"][nome] and o["chave"] == chave)


def _fake_exec(calls, resposta, status=200):
    async def fake(ctx, est, servico, contribuinte, dados, vinc=None):
        calls.append((servico, contribuinte, dados))
        if isinstance(resposta, Exception):
            raise resposta
        return {"status_http": status, "resposta": resposta}
    return fake


async def _pronto(ctx):
    return {"pronto": True, "cnpj_autor": "11444777000161"}


def _wa_ok(srv, monkeypatch, chamadas):
    async def call(o, method, path, body=None, creds=None):
        chamadas.append((path, body))
        return {"messageId": f"TEST_{uuid.uuid4().hex[:8]}"}
    monkeypatch.setattr(srv, "_wa_creds", lambda o: ("inst", "tok", ""))
    monkeypatch.setattr(srv, "_wa_call", call)


# ---- painel da carteira
def test_carteira_status(env):
    h, cids = env["h"], env["cids"]
    for o in _obs(env)["obrigacoes"]:
        if o["client_id"] == cids["TEST_ Alfa EmDia"] or (o["client_id"] == cids["TEST_ Beta Pend"] and o["status"] == "atrasada"):
            assert requests.patch(f"{API}/office/crm/obrigacoes/{o['ob_id']}", json={"status": "feito"}, headers=h).status_code == 200
    g = next(o for o in _obs(env)["obrigacoes"] if o["client_id"] == cids["TEST_ Gama Atraso"] and o["chave"] == "das")
    seed.db.office_obrigacoes.update_one({"ob_id": g["ob_id"]}, {"$set": {"vencimento": "2026-12-01"}})
    j = _obs(env)
    cart = j["carteira"]
    st = {k["nome"]: k["status"] for k in cart["clientes"]}
    assert st["TEST_ Alfa EmDia"] == "em_dia" and st["TEST_ Beta Pend"] == "pendencia" and st["TEST_ Gama Atraso"] == "atraso", st
    assert cart["em_dia"] == 1 and cart["atraso"] == sum(1 for v in st.values() if v == "atraso") >= 1 and cart["pendencia"] == sum(1 for v in st.values() if v == "pendencia") >= 1, cart
    assert cart["clientes"][0]["nome"] == "TEST_ Gama Atraso" and cart["clientes"][0]["atrasadas"] >= 1
    for k in cart["clientes"]:
        assert {"client_id", "nome", "abertas", "atrasadas", "total", "status"} <= set(k) and k["total"] >= k["abertas"] >= k["atrasadas"]


def test_guia_wa_flag(env):
    for o in _obs(env)["obrigacoes"]:
        assert o["guia_wa"] is (o["chave"] in ("das", "das_mei")), o["chave"]
        assert o["guia_enviada_br"] == ""


# ---- endpoint guia-whatsapp (gates via HTTP)
def test_guia_404_outro_escritorio(env):
    r = requests.post(f"{API}/office/crm/obrigacoes/{env['ob_b']}/guia-whatsapp", headers=env["h"])
    assert r.status_code == 404, r.text
    assert requests.post(f"{API}/office/crm/obrigacoes/ob_naoexiste/guia-whatsapp", headers=env["h"]).status_code == 404


def test_guia_422_cc08(env):
    o = next(o for o in _obs(env)["obrigacoes"] if o["chave"] not in ("das", "das_mei"))
    r = requests.post(f"{API}/office/crm/obrigacoes/{o['ob_id']}/guia-whatsapp", headers=env["h"])
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CC-08", r.text


def test_guia_ic_nao_pronto(env):
    o = _ob(env, "TEST_ Beta Pend", "das")
    r = requests.post(f"{API}/office/crm/obrigacoes/{o['ob_id']}/guia-whatsapp", headers=env["h"])
    assert r.status_code in (409, 503) and r.json()["detail"]["codigo"] in ("IC-03", "IC-00"), r.text


# ---- _guia_das_wa com Serpro/Z-API falsos
def test_guia_cc06_sem_procuracao(env, srv, loop, monkeypatch):
    calls = []
    monkeypatch.setattr(srv, "_ic_pronto", _pronto)
    monkeypatch.setattr(srv, "_ic_executar", _fake_exec(calls, {"dados": PDF64}))
    o = _ob(env, "TEST_ Alfa EmDia", "das")
    with pytest.raises(srv.HTTPException) as e:
        loop.run_until_complete(srv.crm_guia_whatsapp(o["ob_id"], ctx=env["ctx"]))
    assert e.value.status_code == 409 and e.value.detail["codigo"] == "CC-06" and calls == []


def test_guia_cc07_sem_pdf(env, srv, loop, monkeypatch):
    monkeypatch.setattr(srv, "_ic_pronto", _pronto)
    _wa_ok(srv, monkeypatch, [])  # o WhatsApp é conferido antes de emitir
    o = _ob(env, "TEST_ Beta Pend", "das")
    for resp, stt in (({"dados": "{}", "mensagens": [{"texto": "Sem débito"}]}, 200), ({"dados": base64.b64encode(b"JVBERnaoepdf").decode()}, 200),
                      ({"dados": "JVBERi0xLjQ"}, 200), ({"dados": PDF64}, 500)):
        monkeypatch.setattr(srv, "_ic_executar", _fake_exec([], resp, stt))
        with pytest.raises(srv.HTTPException) as e:
            loop.run_until_complete(srv.crm_guia_whatsapp(o["ob_id"], ctx=env["ctx"]))
        assert e.value.status_code == 502 and e.value.detail["codigo"] == "CC-07", resp
    monkeypatch.setattr(srv, "_ic_executar", _fake_exec([], {"dados": "{}", "mensagens": [{"texto": "Sem débito"}]}))
    with pytest.raises(srv.HTTPException) as e:
        loop.run_until_complete(srv.crm_guia_whatsapp(o["ob_id"], ctx=env["ctx"]))
    assert "Sem débito" in e.value.detail["texto"]


def test_pdf_da_resposta_aninhado():
    assert rot.pdf_da_resposta({"dados": '[{"pdf": "%s"}]' % PDF64}) == PDF
    assert rot.pdf_da_resposta({"dados": {"x": [{"y": PDF64}]}}) == PDF
    assert rot.pdf_da_resposta({"dados": ""}) is None and rot.pdf_da_resposta({}) is None


def test_guia_cc05_sem_wa_escritorio(env, srv, loop, monkeypatch):
    calls = []
    monkeypatch.setattr(srv, "_ic_pronto", _pronto)
    monkeypatch.setattr(srv, "_ic_executar", _fake_exec(calls, {"dados": PDF64}))
    monkeypatch.setattr(srv, "_wa_creds", lambda o: None)
    o = _ob(env, "TEST_ Beta Pend", "das")
    with pytest.raises(srv.HTTPException) as e:
        loop.run_until_complete(srv.crm_guia_whatsapp(o["ob_id"], ctx=env["ctx"]))
    assert e.value.status_code == 409 and e.value.detail["codigo"] == "CC-05"
    assert len(calls) == 0  # sem WhatsApp do escritório: não emite nem cobra


def test_guia_cc04_sem_wa_cliente(env, srv, loop, monkeypatch):
    calls = []
    monkeypatch.setattr(srv, "_ic_pronto", _pronto)
    monkeypatch.setattr(srv, "_ic_executar", _fake_exec(calls, {"dados": PDF64}))
    o = _ob(env, "TEST_ Gama Atraso", "das")
    with pytest.raises(srv.HTTPException) as e:
        loop.run_until_complete(srv.crm_guia_whatsapp(o["ob_id"], ctx=env["ctx"]))
    assert e.value.status_code == 422 and e.value.detail["codigo"] == "CC-04"
    assert len(calls) == 0  # sem WhatsApp do cliente: não emite nem cobra


def test_guia_sucesso_das_e_mei(env, srv, loop, monkeypatch):
    calls, ch = [], []
    monkeypatch.setattr(srv, "_ic_pronto", _pronto)
    monkeypatch.setattr(srv, "_ic_executar", _fake_exec(calls, {"dados": '{"pdf": "%s"}' % PDF64}))
    _wa_ok(srv, monkeypatch, ch)
    o = _ob(env, "TEST_ Beta Pend", "das")
    assert loop.run_until_complete(srv.crm_guia_whatsapp(o["ob_id"], ctx=env["ctx"])) == {"ok": True, "para": "4321"}
    assert calls[0][0] == "pgdasd_das" and calls[0][2] == {"periodoApuracao": "202611"} and calls[0][1] == "11222333000181"
    assert ch[0][0] == "/send-document/pdf" and ch[0][1]["phone"] == "5511987654321" and ch[0][1]["fileName"] == "DAS-202611.pdf"
    assert ch[0][1]["document"] == "data:application/pdf;base64," + PDF64 and "11/2026" in ch[0][1]["caption"]
    oid = env["oid"]
    assert seed.db.office_obrigacoes.find_one({"ob_id": o["ob_id"]})["guia_enviada_em"]
    assert seed.db.office_wa_msgs.count_documents({"office_id": oid, "phone": "5511987654321", "de_mim": True}) == 1
    cv = seed.db.office_wa_conversas.find_one({"office_id": oid, "phone": "5511987654321"})
    assert cv and "DAS" in cv["ultima"] and cv["client_id"] == env["cids"]["TEST_ Beta Pend"]
    assert seed.db.office_crm_contatos.count_documents({"office_id": oid, "client_id": env["cids"]["TEST_ Beta Pend"], "tipo": "sistema", "texto": {"$regex": "Guia do DAS"}}) == 1
    assert _ob(env, "TEST_ Beta Pend", "das")["guia_enviada_br"] == date.today().strftime("%d/%m/%Y")
    m = _ob(env, "TEST_ Delta MEI", "das_mei")
    assert loop.run_until_complete(srv.crm_guia_whatsapp(m["ob_id"], ctx=env["ctx"]))["para"] == "5432"
    assert calls[-1][0] == "pgmei_das" and calls[-1][2] == {"periodoApuracao": "202611"}


# ---- automações
def test_automacoes_get_put(env):
    h = env["h"]
    j = requests.get(f"{API}/office/crm/automacoes", headers=h).json()
    assert j == {"guia_das_wa": False, "guia_das_dias": 5, "relatorio_wa": False, "pode": True}, j
    assert requests.put(f"{API}/office/crm/automacoes", json={"guia_das_wa": True, "guia_das_dias": 7, "relatorio_wa": True}, headers=h).status_code == 200
    j = requests.get(f"{API}/office/crm/automacoes", headers=h).json()
    assert j == {"guia_das_wa": True, "guia_das_dias": 7, "relatorio_wa": True, "pode": True}, j
    for d in (0, 16, 30):
        assert requests.put(f"{API}/office/crm/automacoes", json={"guia_das_dias": d}, headers=h).status_code == 422
    m = env["membro"]
    rm = requests.get(f"{API}/office/crm/automacoes", headers=m)
    assert rm.status_code == 200 and rm.json()["pode"] is False, rm.text
    assert requests.put(f"{API}/office/crm/automacoes", json={"guia_das_wa": False}, headers=m).status_code == 403
    assert requests.get(f"{API}/office/crm/automacoes", headers=h).json()["guia_das_wa"] is True


# ---- rotina diária (guia do DAS), só o escritório de teste
def test_rotina_diaria_guia(env, srv, loop, monkeypatch):
    oid = env["oid"]
    seed.db.offices.update_one({"office_id": oid}, {"$set": {"crm_auto": {"guia_das_wa": True, "guia_das_dias": 7, "relatorio_wa": False}}})
    seed.db.integra_contador.update_one({"office_id": oid}, {"$set": {"office_id": oid, "cnpj_autor": "11444777000161"}}, upsert=True)
    seed.db.office_obrigacoes.update_many({"office_id": oid, "chave": {"$in": ["das", "das_mei"]}}, {"$unset": {"guia_enviada_em": ""}})
    calls, ch = [], []
    monkeypatch.setattr(srv, "db", _Db(srv.db, oid))
    monkeypatch.setattr(srv._ic, "ativo", lambda: True)
    monkeypatch.setattr(srv, "_ic_pronto", _pronto)

    async def ex(ctx, est, servico, contribuinte, dados, vinc=None):
        calls.append(servico)
        return {"status_http": 200, "resposta": {"dados": PDF64} if servico in ("pgdasd_das", "pgmei_das") else {}}
    monkeypatch.setattr(srv, "_ic_executar", ex)
    _wa_ok(srv, monkeypatch, ch)
    notes = []

    async def nt(uid, titulo, msg, *a, **k):
        notes.append((uid, titulo, msg))
    monkeypatch.setattr(srv, "_notify", nt)
    n = {"i": 0}
    real_sleep = asyncio.sleep

    async def sl(s):
        n["i"] += 1
        if n["i"] > 1:
            raise KeyboardInterrupt("stop")
        await real_sleep(0)
    monkeypatch.setattr(srv.asyncio, "sleep", sl)
    with pytest.raises(KeyboardInterrupt):
        loop.run_until_complete(srv._ic_rotina_diaria())
    guias = [c for c in calls if c in ("pgdasd_das", "pgmei_das")]
    # Beta (das, ok), Delta (das_mei, ok), Gama (vencimento 2026-12-01 já passou: fora), Alfa (feito: fora)
    assert sorted(guias) == ["pgdasd_das", "pgmei_das"], calls
    assert len(ch) == 2
    g = [x for x in notes if x[1] == "Guias do DAS enviadas"]
    assert g and "2 guia" in g[0][2] and g[0][0] == env["uid"], notes
    assert seed.db.integra_contador.find_one({"office_id": oid})["ultima_rotina"] == date.today().isoformat()


def test_rotina_diaria_para_no_402(env, srv, loop, monkeypatch):
    oid = env["oid"]
    seed.db.integra_contador.update_one({"office_id": oid}, {"$unset": {"ultima_rotina": ""}})
    seed.db.office_obrigacoes.update_many({"office_id": oid, "chave": {"$in": ["das", "das_mei"]}}, {"$unset": {"guia_enviada_em": ""}})
    calls = []
    monkeypatch.setattr(srv, "db", _Db(srv.db, oid))
    monkeypatch.setattr(srv._ic, "ativo", lambda: True)
    monkeypatch.setattr(srv, "_ic_pronto", _pronto)

    async def ex(ctx, est, servico, contribuinte, dados, vinc=None):
        calls.append(servico)
        if servico in ("pgdasd_das", "pgmei_das"):
            raise srv.HTTPException(status_code=402, detail="sem_creditos")
        return {"status_http": 200, "resposta": {}}
    monkeypatch.setattr(srv, "_ic_executar", ex)
    _wa_ok(srv, monkeypatch, [])  # WhatsApp conectado: a guia chega a ser emitida (e o 402 para o laço)
    notes = []

    async def nt(uid, titulo, msg, *a, **k):
        notes.append((titulo, msg))
    monkeypatch.setattr(srv, "_notify", nt)
    n = {"i": 0}

    async def sl(s):
        n["i"] += 1
        if n["i"] > 1:
            raise KeyboardInterrupt("stop")
    monkeypatch.setattr(srv.asyncio, "sleep", sl)
    with pytest.raises(KeyboardInterrupt):
        loop.run_until_complete(srv._ic_rotina_diaria())
    assert len([c for c in calls if c in ("pgdasd_das", "pgmei_das")]) == 1, calls
    assert any(t == "Guias do DAS enviadas" and "1 não saíram" in m for t, m in notes), notes


# ---- fechamento mensal com relatório pelo WhatsApp
def test_fechamento_mensal_relatorio_wa(env, srv, loop, monkeypatch):
    oid = env["oid"]
    seed.db.offices.update_one({"office_id": oid}, {"$set": {"crm_auto": {"guia_das_wa": False, "guia_das_dias": 5, "relatorio_wa": True}}})
    seed.db.office_crm_fechamentos.delete_many({"office_id": oid})
    monkeypatch.setattr(srv, "db", _Db(srv.db, oid))
    env_calls = []

    async def rel(ctx, cid, d0, d1):
        env_calls.append((ctx["office_id"], cid, d0, d1))
        return "0000"
    monkeypatch.setattr(srv, "_crm_rel_wa", rel)
    notes = []

    async def nt(uid, titulo, msg, *a, **k):
        notes.append((uid, titulo, msg))
    monkeypatch.setattr(srv, "_notify", nt)
    loop.run_until_complete(srv._crm_fechamento_mensal())
    cids = env["cids"]
    assert {c[1] for c in env_calls} == {cids["TEST_ Beta Pend"], cids["TEST_ Delta MEI"]}, env_calls  # só quem tem WhatsApp
    assert env_calls[0][2] == date(2026, 11, 1) and env_calls[0][3] == date(2026, 11, 30)
    assert any(t.startswith("Relatórios de 11/2026 enviados") and "2 relatório" in m for _, t, m in notes), notes
    assert seed.db.office_crm_fechamentos.count_documents({"office_id": oid, "mes": "2026-11"}) == 1
    # segunda vez no mesmo mês não reenvia
    env_calls.clear()
    loop.run_until_complete(srv._crm_fechamento_mensal())
    assert env_calls == []


def test_fechamento_mensal_desiste_5_falhas(env, srv, loop, monkeypatch):
    oid = env["oid"]
    for i in range(7):
        r = requests.post(f"{API}/office/crm/clientes", json={"name": f"TEST_ WA {i}", "etapa": "analise", "area": "Simples Nacional", "whatsapp": f"1199999000{i}"}, headers=env["h"])
        assert r.status_code in (200, 201)
        requests.patch(f"{API}/office/crm/clientes/{r.json()['client_id']}", json={"whatsapp": f"1199999000{i}"}, headers=env["h"])
    seed.db.office_crm_fechamentos.delete_many({"office_id": oid})
    monkeypatch.setattr(srv, "db", _Db(srv.db, oid))
    n = []

    async def rel(ctx, cid, d0, d1):
        n.append(cid)
        raise srv.HTTPException(status_code=409, detail="CC-05")
    monkeypatch.setattr(srv, "_crm_rel_wa", rel)
    notes = []

    async def nt(uid, titulo, msg, *a, **k):
        notes.append((titulo, msg))
    monkeypatch.setattr(srv, "_notify", nt)
    loop.run_until_complete(srv._crm_fechamento_mensal())
    assert len(n) == 5, n
    assert any("0 relatório" in m and "5 não saíram" in m for _, m in notes), notes


def test_relatorio_whatsapp_endpoint_ok(env, srv, loop, monkeypatch):
    ch = []
    _wa_ok(srv, monkeypatch, ch)
    out = loop.run_until_complete(srv.crm_relatorio_whatsapp(srv.RelEnvioIn(client_id=env["cids"]["TEST_ Beta Pend"]), ctx=env["ctx"]))
    assert out == {"ok": True, "para": "4321"} and ch[0][0] == "/send-document/pdf" and ch[0][1]["document"].startswith("data:application/pdf;base64,JVBER")
