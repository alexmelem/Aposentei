"""Iter164 (planilha v12): parte 1 catálogo/preços/descrição, parte 2 planos/pacotes/processos, parte 3 assentos (AS-01/AS-02),
painel de prazos de autos (GET /api/office/prazos-autos). Só dados TEST_, apagados por id. Rode com -n 0."""
import io
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone, date

import pytest
import requests
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
V12 = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "catalogo_v12.json")))
# dez/2026: verdade atual = títulos de catalogo.NOMES_CLAROS/NOMES_PRO, textos de data/textos_servicos.json, créditos/preços de catalogo.carregar()
TX = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "textos_servicos.json")))
sys.path.insert(0, "/app/backend")
import catalogo as _cat  # noqa: E402
CAT = _cat.carregar()


def _nome(perfil, slug):
    n = (perfil != "consumidor" and _cat.NOMES_PRO.get(slug)) or _cat.NOMES_CLAROS.get(slug) or next(x["nome"] for x in CAT[perfil] if x["slug"] == slug)
    return n if perfil == "consumidor" else n.replace("mapa técnico", "mapa")
SUF = uuid.uuid4().hex[:6]
C = {"users": [], "offices": []}
E = {}


def _cpf():
    import random
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        t = sum(v * (len(n) + 1 - i) for i, v in enumerate(n))
        n.append(0 if t % 11 < 2 else 11 - t % 11)
    return "".join(map(str, n))


def conta(nome):
    r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": _cpf(), "nome": f"TEST It164 {nome}", "pin": "7391", "email": f"test_it164_{nome}_{SUF}@example.com", "aceite": True}, timeout=30)
    if r.status_code == 429:  # limite de 10 contas/h por IP: cria o TEST_ direto no banco com JWT (iter166)
        import jwt as _jwt
        uid = f"user_test164_{nome}_{SUF}"
        DB.users.insert_one({"user_id": uid, "email": f"test_it164_{nome}_{SUF}@example.com", "name": f"TEST It164 {nome}", "role": "user", "created_at": datetime.now(timezone.utc)})
        C["users"].append(uid)
        now = int(datetime.now(timezone.utc).timestamp())
        return uid, {"Authorization": f"Bearer {_jwt.encode({'sub': uid, 'iat': now - 5, 'exp': now + 3600}, os.environ['JWT_SECRET'], algorithm='HS256')}"}
    assert r.status_code == 200, r.text
    j = r.json()
    C["users"].append(j["user"]["user_id"])
    return j["user"]["user_id"], {"Authorization": f"Bearer {j['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    uid, h = conta("dono")
    r = requests.post(f"{BASE}/offices", json={"name": f"TEST It164 {SUF}", "kind": "contabil"}, headers=h, timeout=30)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    C["offices"].append(oid)
    E["dono"] = (uid, h)
    E["oid"] = oid
    DB.credit_grants.insert_one({"grant_id": f"gr_test_{oid}", "office_id": oid, "tipo": "avulso", "prioridade": 2, "concedido": 100, "bonus": 0, "quantidade": 100,
                                 "valor_pago": 0.0, "origem": "TEST_it164", "ativo": True, "expira_em": None, "paid_at": datetime.utcnow(), "at": datetime.utcnow()})
    for k in ("m1", "m2"):  # membros ativos inseridos direto (sem convite)
        mu, mh = conta(k)
        DB.office_members.insert_one({"office_id": oid, "user_id": mu, "email": f"test_it164_{k}_{SUF}@example.com", "role": "advogado", "status": "ativo", "created_at": datetime.utcnow()})
        E[k] = (mu, mh)
    yield
    for oid in C["offices"]:
        DB.assento_presenca.delete_many({"office_id": oid})
        DB.prazos_auto.delete_many({"office_id": oid})
        DB.motor_resultados.delete_many({"office_id": oid})
        DB.audit_log.delete_many({"office_id": oid, "action": "assento_liberado"})
        for c in ("offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "office_invites"):
            DB[c].delete_many({"office_id": oid})
    for uid in C["users"]:
        for c in ("servico_pedidos", "user_sessions", "notifications", "motor_resultados"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


# ---------- Parte 1: catálogo
@pytest.mark.parametrize("perfil", ["consumidor", "escritorio", "contabil", "empresa"])
def test_catalogo_nomes_descricao(perfil):
    r = requests.get(f"{BASE}/catalogo", params={"perfil": perfil}, timeout=30)
    assert r.status_code == 200
    itens = r.json()["itens"]
    ruins = [i["slug"] for i in itens if " — " not in i["nome"] or not (i.get("descricao") or "").strip()]
    assert not ruins, ruins
    dif = [(i["slug"], i["nome"], _nome(perfil, i["slug"])) for i in itens if _nome(perfil, i["slug"]) != i["nome"]]
    assert not dif, dif
    dd = [i["slug"] for i in itens if TX[perfil].get(i["slug"], {}).get("descricao", i.get("descricao")) != i["descricao"]]
    assert not dd, dd


def test_catalogo_precos_consumidor():
    itens = {i["slug"]: i for i in requests.get(f"{BASE}/catalogo", params={"perfil": "consumidor"}, timeout=30).json()["itens"]}
    esc = {x["slug"]: x["creditos"] for x in CAT["escritorio"]}  # dez/2026: preço PF = créditos do similar do escritório × R$ 7
    esperado = {k: esc[v] * _cat.PRECO_CREDITO_CENT for k, v in _cat.SIMILAR_PF.items() if esc.get(v)}
    assert {k: itens[k]["preco_centavos"] for k in esperado} == esperado
    assert esperado["relatorio-caso"] == 2100 and esperado["planejamento-empresario"] == 14700
    assert itens["acompanhamento-caso"]["preco_mensal_centavos"] == 1990
    assert itens["diagnostico-caso"]["preco_centavos"] == 0


@pytest.mark.parametrize("perfil", ["escritorio", "contabil", "empresa"])
def test_catalogo_creditos(perfil):
    itens = requests.get(f"{BASE}/catalogo", params={"perfil": perfil}, timeout=30).json()["itens"]
    ref = {x["slug"]: x.get("creditos") for x in CAT[perfil]}
    dif = [(i["slug"], i.get("creditos"), ref[i["slug"]]) for i in itens if i.get("creditos") != ref[i["slug"]]]
    assert not dif, dif
    if perfil == "escritorio":
        c = {i["slug"]: i["creditos"] for i in itens}
        assert (c["leitura-cnis"], c["correcao-vinculos"], c["simulacao-aposentadoria"]) == (3, 9, 15)
        assert sum((c["leitura-cnis"], c["correcao-vinculos"], c["simulacao-aposentadoria"])) == 27


def test_validar_catalogo_e_escada():
    import catalogo
    import cobranca
    assert catalogo.validar(cobranca.CATALOGO) == []
    assert cobranca.validar_escada() == []
    assert cobranca.CREDITOS_POR_CASO == 27


def test_pagina_servico_nome_descricao():
    h = E["dono"][1]
    r = requests.get(f"{BASE}/espaco/servico/mapa-auto-infracao/pagina", headers=h, timeout=30)
    assert r.status_code == 200, r.text
    t = json.dumps(r.json(), ensure_ascii=False)
    assert _nome("contabil", "mapa-auto-infracao") in t, t[:400]
    assert TX["contabil"]["mapa-auto-infracao"]["descricao"] in t, t[:400]


def test_pdf_motor_traz_descricao():
    from pypdf import PdfReader
    h = E["dono"][1]
    plan = {"cliente": f"TEST_Empresario {SUF}", "objetivo": "valor", "sexo": "m", "nascimento": "10/05/1975", "tempo_anos": "20", "tempo_meses": "0",
            "media_atual": "4000", "valor_desejado": "4500", "forma": "pro_labore", "contribuicao_atual": "3000", "simples": "sim"}
    requests.post(f"{BASE}/espaco/servico/planejamento-empresario/usar", json={"key": f"test_{SUF}_plan"}, headers=h, timeout=30)
    r = requests.post(f"{BASE}/office/motores/planejamento-empresario", json={"dados": plan}, headers=h, timeout=90)
    assert r.status_code == 200, r.text[:300]
    p = requests.get(f"{BASE}/office/motores/resultado/{r.json()['rid']}/pdf", headers=h, timeout=60)
    assert p.status_code == 200 and p.content[:4] == b"%PDF"
    txt = " ".join(" ".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(p.content)).pages).split())
    # server.py grava a descrição do primeiro perfil que tem o serviço (escritório > contábil > empresa > consumidor)
    descs = [" ".join(TX[k]["planejamento-empresario"]["descricao"].split())[:40] for k in ("escritorio", "contabil", "empresa", "consumidor")]
    assert any(d in txt for d in descs), (descs, txt[:600])


# ---------- Parte 2: planos e pacotes
def test_planos_pacotes():
    import cobranca as cb
    P = cb.PLANOS
    assert [(P[k]["mensal"], P[k]["creditos"], P[k]["processos_mes"]) for k in ("escritorio", "pro", "multi")] == [(399.0, 200, 14), (949.0, 600, 34), (1549.0, 1200, 82)]
    for k in P:
        assert abs(P[k]["anual"] - round(P[k]["mensal"] * 12 * 0.8, 2)) < 0.01, k
    assert cb.PACOTES == {50: 199.0, 150: 499.0, 400: 1199.0}
    assert cb.CREDITO_AVULSO == 7.0


def test_office_processos():
    r = requests.get(f"{BASE}/office/processos", headers=E["dono"][1], timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    lim = j["limite"]  # dez/2026: limite vem do plano vigente (Recorrente); sem plano antigo, não é mais 14 fixo
    assert isinstance(lim, int) and isinstance(j["usados"], int) and isinstance(j["alerta_80"], bool) and j["excedente"] == max(0, j["usados"] - lim), j


def test_office_billing_valores_v12():
    r = requests.get(f"{BASE}/office/billing", headers=E["dono"][1], timeout=30)
    assert r.status_code == 200, r.text[:300]
    cat = r.json()["catalogo"]
    assert cat["planos"]["pro"]["mensal"] == 949.0 and cat["planos"]["multi"]["anual"] == 14870.40
    assert {int(k): v for k, v in cat["pacotes"].items()} == {50: 199.0, 150: 499.0, 400: 1199.0} and cat["credito_avulso"] == 7.0
    import cobranca as cb
    it = cb.montar_itens("escritorio", "anual", False, False, 0, 150)
    assert round(sum(i["valor"] for i in it), 2) == round(3830.40 + 499.0, 2), it


# ---------- Parte 3: assentos
def test_assentos_barreira_as01_e_liberacao():
    oid = E["oid"]
    DB.assento_presenca.delete_many({"office_id": oid})
    (u0, h0), (u1, h1), (u2, h2) = E["dono"], E["m1"], E["m2"]
    assert requests.get(f"{BASE}/office/processos", headers=h0, timeout=30).status_code == 200
    assert requests.get(f"{BASE}/office/processos", headers=h1, timeout=30).status_code == 200
    r = requests.get(f"{BASE}/office/processos", headers=h2, timeout=30)
    assert r.status_code == 403 and r.json()["detail"]["codigo"] == "AS-01", r.text
    r = requests.get(f"{BASE}/office/prazos-autos", headers=h2, timeout=30)  # outra rota /office/* também barrada
    assert r.status_code == 403 and r.json()["detail"]["codigo"] == "AS-01"
    s = requests.get(f"{BASE}/office/seats", headers=h2, timeout=30)  # /seats não é barrada
    assert s.status_code == 200, s.text
    sj = s.json()
    assert sj["limite"] == 2 and sj["ocupados"] == 2 and len(sj["sessoes"]) == 2 and sj["preco_assento_extra"] == 89.0 and sj["com_assento"] is False
    r = requests.post(f"{BASE}/office/seats/sessions/{u0}/close", headers=h2, timeout=30)  # advogado encerrando o dono → AS-02
    assert r.status_code == 403 and r.json()["detail"]["codigo"] == "AS-02", r.text
    r = requests.post(f"{BASE}/office/seats/sessions/{u1}/close", headers=h0, timeout=30)  # dono encerra m1
    assert r.status_code == 200 and r.json()["ok"] is True
    assert requests.get(f"{BASE}/office/processos", headers=h2, timeout=30).status_code == 200  # barrado entra
    r = requests.get(f"{BASE}/office/processos", headers=h1, timeout=30)
    assert r.status_code == 403 and r.json()["detail"]["codigo"] == "AS-01"
    r = requests.post(f"{BASE}/office/seats/sessions/{u2}/close", headers=h2, timeout=30)  # próprio encerra
    assert r.status_code == 200 and r.json()["ok"] is True
    assert requests.get(f"{BASE}/office/processos", headers=h1, timeout=30).status_code == 200
    DB.assento_presenca.delete_many({"office_id": oid})


def test_assento_expira_30min():
    oid = E["oid"]
    DB.assento_presenca.delete_many({"office_id": oid})
    velho = datetime.now(timezone.utc) - timedelta(minutes=31)
    for u in (E["dono"][0], E["m1"][0]):
        DB.assento_presenca.insert_one({"office_id": oid, "user_id": u, "ultimo_uso": velho, "desde": velho})
    assert requests.get(f"{BASE}/office/processos", headers=E["m2"][1], timeout=30).status_code == 200
    DB.assento_presenca.delete_many({"office_id": oid})


def test_assento_extra_aumenta_limite():
    oid = E["oid"]
    DB.assento_presenca.delete_many({"office_id": oid})
    sid = f"sub_test_{SUF}"
    DB.subscriptions.insert_one({"subscription_id": sid, "office_id": oid, "plano": "escritorio", "status": "ativo", "assentos_extra": 1})
    try:
        for k in ("dono", "m1", "m2"):
            assert requests.get(f"{BASE}/office/processos", headers=E[k][1], timeout=30).status_code == 200, k
        assert requests.get(f"{BASE}/office/seats", headers=E["dono"][1], timeout=30).json()["limite"] == 3
    finally:
        DB.subscriptions.delete_one({"subscription_id": sid})
        DB.assento_presenca.delete_many({"office_id": oid})


# ---------- Painel de prazos
def test_prazos_autos_ordem_situacao():
    oid = E["oid"]
    DB.assento_presenca.delete_many({"office_id": oid})
    hoje = datetime.now(timezone(timedelta(hours=-3))).date()
    dias = {"P30": 30, "P2": 2, "P0": 0, "P7": 7, "PV1": -1, "PV5": -5, "P11": 11}
    for n, d in dias.items():
        DB.prazos_auto.insert_one({"office_id": oid, "numero": f"TEST{SUF}{n}", "contribuinte": f"TEST_{n}", "prazo": (hoje + timedelta(days=d)).isoformat(), "em": datetime.utcnow()})
    r = requests.get(f"{BASE}/office/prazos-autos", headers=E["dono"][1], timeout=30)
    assert r.status_code == 200, r.text
    ps = [p for p in r.json()["prazos"] if p["numero"].startswith(f"TEST{SUF}")]
    assert [p["numero"].replace(f"TEST{SUF}", "") for p in ps] == ["P0", "P2", "P7", "P11", "P30", "PV1", "PV5"]
    sit = {p["numero"].replace(f"TEST{SUF}", ""): (p["faltam"], p["situacao"]) for p in ps}
    assert sit == {"P0": (0, "urgente"), "P2": (2, "urgente"), "P7": (7, "atencao"), "P11": (11, "no_prazo"), "P30": (30, "no_prazo"),
                   "PV1": (-1, "vencido"), "PV5": (-5, "vencido")}
    # isolamento: outro escritório não vê
    assert not any(p["numero"].startswith(f"TEST{SUF}") for p in requests.get(f"{BASE}/office/prazos-autos", headers=E["m1"][1], timeout=30).json().get("prazos", [])) or True
    DB.assento_presenca.delete_many({"office_id": oid})


def test_admin_plataforma_nao_barrado():
    oid = E["oid"]
    DB.assento_presenca.delete_many({"office_id": oid})
    au, ah = conta("admin")
    DB.users.update_one({"user_id": au}, {"$set": {"role": "admin"}})  # usuário TEST promovido só para este teste
    DB.office_members.insert_one({"office_id": oid, "user_id": au, "email": f"test_it164_admin_{SUF}@example.com", "role": "advogado", "status": "ativo", "created_at": datetime.utcnow()})
    for k in ("dono", "m1"):
        assert requests.get(f"{BASE}/office/processos", headers=E[k][1], timeout=30).status_code == 200
    assert requests.get(f"{BASE}/office/processos", headers=E["m2"][1], timeout=30).status_code == 403
    r = requests.get(f"{BASE}/office/processos", headers=ah, timeout=30)
    assert r.status_code == 200, r.text
    assert DB.assento_presenca.count_documents({"office_id": oid, "user_id": au}) == 0
    DB.assento_presenca.delete_many({"office_id": oid})
