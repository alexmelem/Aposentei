"""Iter166: landing /api/conheca (novos serviços + planos v12, sem 'casos completos'/'assento'), textos AS-01/AS-02 com 'usuário',
preço do usuário adicional por plano e item de cobrança 'Usuário adicional'. Usuários TEST_ criados direto no banco com JWT
(evita o limite de 10 contas/h por IP). Só dados TEST_, apagados por id. Rode com -n 0."""
import os
import re
import html
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from pymongo import MongoClient

BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SECRET = os.environ["JWT_SECRET"]
SUF = uuid.uuid4().hex[:6]
C = {"users": [], "offices": [], "orders": [], "subs": []}
E = {}
PROIBIDOS = ("casos completos", "processos completos", "caso completo", "assento")


def _user(nome):
    uid = f"user_test166_{nome}_{SUF}"
    DB.users.insert_one({"user_id": uid, "email": f"test_it166_{nome}_{SUF}@example.com", "name": f"TEST It166 {nome}", "role": "user",
                         "created_at": datetime.now(timezone.utc)})
    C["users"].append(uid)
    now = int(datetime.now(timezone.utc).timestamp())
    tok = jwt.encode({"sub": uid, "iat": now - 5, "exp": now + 3600}, SECRET, algorithm="HS256")
    return uid, {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    uid, h = _user("dono")
    r = requests.post(f"{BASE}/offices", json={"name": f"TEST It166 {SUF}", "kind": "contabil"}, headers=h, timeout=30)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    C["offices"].append(oid)
    E.update(dono=(uid, h), oid=oid)
    for k in ("m1", "m2"):
        mu, mh = _user(k)
        DB.office_members.insert_one({"office_id": oid, "user_id": mu, "email": f"test_it166_{k}_{SUF}@example.com", "role": "advogado", "status": "ativo", "created_at": datetime.utcnow()})
        E[k] = (mu, mh)
    yield
    for o in C["orders"]:
        DB.billing_orders.delete_one({"order_id": o})
    for oid in C["offices"]:
        DB.assento_presenca.delete_many({"office_id": oid})
        DB.audit_log.delete_many({"office_id": oid, "action": "assento_liberado"})
        for c in ("offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "office_invites", "billing_orders"):
            DB[c].delete_many({"office_id": oid})
    for uid in C["users"]:
        for c in ("user_sessions", "notifications", "acesso_espaco_log"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


def _texto_visivel(t):
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", t, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))


# landing: seções novas, números v12 e nenhuma palavra proibida (inclui JSON-LD e meta)
def test_landing_novos_servicos_e_planos():
    r = requests.get(f"{BASE}/conheca", timeout=30)
    assert r.status_code == 200
    txt = _texto_visivel(r.text)
    # dez/2026: serviços novos + Planos Recorrentes (nomes e usuário adicional vindos de /api/catalogo)
    ws = ["Isenção de IR", "acima do teto", "em atraso", "empresário", "Auto de infração", "minuta", "Planos Recorrentes", "20%"]
    for perfil in ("escritorio", "contabil", "empresa"):
        for p in requests.get(f"{BASE}/catalogo", params={"perfil": perfil}, timeout=30).json()["planos"]:
            ws += [p["nome"], "Usuário adicional: R$ " + f"{p['assento_extra']:.0f}"]
    for w in ws:
        assert w in txt, w
    assert "R$ 399" not in txt and "Pacotes" not in txt
    low = r.text.lower()
    for w in PROIBIDOS:
        assert w not in low, w


# AS-01: dono + m1 ocupam os 2 do Escritório; m2 recebe texto com "usuários do plano conectados", sem "assento"
def test_as01_texto_usuario():
    DB.assento_presenca.delete_many({"office_id": E["oid"]})
    assert requests.get(f"{BASE}/office/processos", headers=E["dono"][1], timeout=30).status_code == 200
    assert requests.get(f"{BASE}/office/processos", headers=E["m1"][1], timeout=30).status_code == 200
    r = requests.get(f"{BASE}/office/processos", headers=E["m2"][1], timeout=30)
    assert r.status_code == 403, r.text
    d = r.json()["detail"]
    assert d["codigo"] == "AS-01" and "2 usuários do plano conectados" in d["texto"] and "usuário adicional" in d["texto"]
    assert "assento" not in d["texto"].lower()
    assert d["assentos"] == {"limite": 2, "ocupados": 2}


# AS-02: membro tentando encerrar a sessão do dono
def test_as02_texto_usuario():
    r = requests.post(f"{BASE}/office/seats/sessions/{E['dono'][0]}/close", headers=E["m1"][1], timeout=30)
    assert r.status_code == 403, r.text
    d = r.json()["detail"]
    assert d["codigo"] == "AS-02" and "usuário" in d["texto"] and "assento" not in d["texto"].lower()


# seats: preço do usuário adicional segue o plano (Escritório 89, Pro 69, Multi 59)
@pytest.mark.parametrize("plano,preco,limite", [("escritorio", 89.0, 2), ("pro", 69.0, 6), ("multi", 59.0, 12)])
def test_seats_preco_por_plano(plano, preco, limite):
    DB.subscriptions.delete_many({"office_id": E["oid"]})
    DB.subscriptions.insert_one({"subscription_id": f"sub_t166_{SUF}_{plano}", "office_id": E["oid"], "plano": plano, "status": "ativo"})
    try:
        r = requests.get(f"{BASE}/office/seats", headers=E["dono"][1], timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["preco_assento_extra"] == preco and j["limite"] == limite and j["pode_gerir"] is True
    finally:
        DB.subscriptions.delete_many({"office_id": E["oid"]})


# item de cobrança "Usuário adicional N" e valor do usuário adicional no plano Pro (v12: R$ 69)
def test_pedido_item_usuario_adicional():
    DB.assento_presenca.delete_many({"office_id": E["oid"]})
    pl = requests.get(f"{BASE}/catalogo", params={"perfil": "contabil"}, timeout=30).json()["planos"][0]  # dez/2026: só Recorrente do perfil à venda
    r = requests.post(f"{BASE}/office/billing/orders", json={"plano": pl["plano"], "periodicidade": "mensal", "ia": False, "pacote_creditos": 0, "assentos_extra": 1,
                                                            "marca_propria": False, "forma": "PIX"}, headers=E["dono"][1], timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    C["orders"].append(j["order_id"])
    it = [i for i in j["itens"] if i["codigo"] == "assento"]
    assert it and it[0]["descricao"].startswith("Usuário adicional 1")  # dez/2026: "(mensal)" no fim
    assert all("assento" not in i["descricao"].lower() and "casos completos" not in i["descricao"].lower() for i in j["itens"])
    assert it[0]["valor"] == pl["assento_extra"], f"usuário adicional cobrado a R$ {it[0]['valor']} (catálogo diz R$ {pl['assento_extra']})"


# billing: catálogo de planos com créditos e usuários (o que a tela /planos mostra)
def test_billing_catalogo_planos():
    r = requests.get(f"{BASE}/office/billing", headers=E["dono"][1], timeout=30)
    assert r.status_code == 200, r.text
    p = r.json()["catalogo"]["planos"]
    assert (p["escritorio"]["creditos"], p["pro"]["creditos"], p["multi"]["creditos"]) == (200, 600, 1200)
    assert (p["escritorio"]["assentos"], p["pro"]["assentos"], p["multi"]["assentos"]) == (2, 6, 12)
    assert (p["escritorio"]["mensal"], p["pro"]["mensal"], p["multi"]["mensal"]) == (399.0, 949.0, 1549.0)
    assert r.json()["catalogo"]["taxas"]["assento"]["nome"] == "Usuário adicional"
