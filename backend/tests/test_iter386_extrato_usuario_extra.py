# Iter386: Extrato de créditos (GET /api/office/creditos/extrato) e compra rápida de usuário extra (POST /api/office/billing/orders assentos_extra)
import os
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
TAG = uuid.uuid4().hex[:6]


def mk_user(tag):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i386{tag}{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i386 {tag}", "role": "patient", "created_at": now,
                         "perfil_inicial": "contabil", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, f"{uid.lower()}@exemplo.com", tok


@pytest.fixture(scope="module")
def env():
    o_uid, _, o_tok = mk_user("dono")
    H = {"Authorization": f"Bearer {o_tok}"}
    r = requests.post(f"{API}/offices", headers=H, json={"name": f"TEST_i386 Contabil {TAG}", "kind": "contabil"}, timeout=30)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    a_uid, a_em, a_tok = mk_user("apoio")
    inv = requests.post(f"{API}/office/invites", headers=H, json={"email": a_em, "role": "apoio"}, timeout=30)
    assert inv.status_code == 200, inv.text
    acc = requests.post(f"{API}/convites/{inv.json()['invite_token']}/aceitar", headers={"Authorization": f"Bearer {a_tok}"}, timeout=30)
    assert acc.status_code == 200, acc.text
    t = datetime.now(timezone.utc)
    g = lambda gid, conc, qtd, exp, paid, valor: {"grant_id": gid, "office_id": oid, "tipo": "pacote", "prioridade": 2, "concedido": conc, "bonus": 0,
                                                   "quantidade": qtd, "valor_pago": valor, "origem": f"TEST_{gid}", "ativo": True, "expira_em": exp, "paid_at": paid, "at": paid}
    grants = [g(f"gr_TEST_vig{TAG}", 10, 7, t + timedelta(days=20), t - timedelta(days=345), 50.0),
              g(f"gr_TEST_venc{TAG}", 5, 3, t - timedelta(days=2), t - timedelta(days=367), 25.0),
              g(f"gr_TEST_esg{TAG}", 5, 0, t + timedelta(days=200), t - timedelta(days=165), 25.0)]
    db.credit_grants.insert_many([dict(x) for x in grants])
    usos = [{"office_id": oid, "grant_id": grants[0]["grant_id"], "motivo": "ia-conversa", "em": t - timedelta(hours=3)},
            {"office_id": oid, "grant_id": grants[0]["grant_id"], "motivo": "ia-conversa", "em": t - timedelta(hours=2)},
            {"office_id": oid, "grant_id": grants[0]["grant_id"], "motivo": "leitura:abc", "em": t - timedelta(hours=1)},
            {"office_id": oid, "grant_id": grants[1]["grant_id"], "motivo": "leitura:x", "em": t - timedelta(days=100)},
            {"office_id": oid, "grant_id": grants[1]["grant_id"], "motivo": "leitura:y", "em": t - timedelta(days=90)}] + \
           [{"office_id": oid, "grant_id": grants[2]["grant_id"], "motivo": "ia-conversa", "em": t - timedelta(days=10 + i)} for i in range(5)]
    db.credit_usos_extra.insert_many([dict(x) for x in usos])
    yield {"oid": oid, "H": H, "HA": {"Authorization": f"Bearer {a_tok}"}, "g": [x["grant_id"] for x in grants], "owner": o_uid, "apoio": a_uid}
    db.credit_usos_extra.delete_many({"office_id": oid, "grant_id": {"$in": [x["grant_id"] for x in grants]}})
    db.credit_grants.delete_many({"grant_id": {"$in": [x["grant_id"] for x in grants]}})
    db.billing_orders.delete_many({"office_id": oid})
    for c in ("office_members", "office_invites", "assento_presenca", "acesso_espaco_log", "subscriptions", "office_prefs"):
        db[c].delete_many({"office_id": oid})
    db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_i386"}})
    for u in (o_uid, a_uid):
        db.user_sessions.delete_many({"user_id": u})
        db.acesso_sessoes.delete_many({"user_id": u})
        db.users.delete_one({"user_id": u, "name": {"$regex": "^TEST_i386"}})


class TestExtrato:
    def test_extrato_shape(self, env):
        r = requests.get(f"{API}/office/creditos/extrato", headers=env["H"], timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        for k in ("plano", "antigos", "avulsos_restam", "restam", "pacotes"):
            assert k in d
        assert set(d["plano"]) >= {"limite", "usados"}
        assert len(d["pacotes"]) == 3
        assert d["avulsos_restam"] == 7  # só o vigente conta
        assert d["restam"] == d["avulsos_restam"] + d["antigos"] + max(0, d["plano"]["limite"] - d["plano"]["usados"])

    def test_ordem_por_compra_desc(self, env):
        d = requests.get(f"{API}/office/creditos/extrato", headers=env["H"], timeout=30).json()
        ids = [p["grant_id"] for p in d["pacotes"]]
        assert ids == [env["g"][2], env["g"][0], env["g"][1]], ids

    def test_pacote_vigente(self, env):
        d = requests.get(f"{API}/office/creditos/extrato", headers=env["H"], timeout=30).json()
        p = next(x for x in d["pacotes"] if x["grant_id"] == env["g"][0])
        assert p["situacao"] == "ativo" and p["creditos"] == 10 and p["usados"] == 3 and p["restam"] == 7 and p["valor"] == 50.0
        assert p["vence_em_dias"] in (19, 20)
        assert p["vence_em"] and p["comprado_em"]
        gastos = {x["servico"]: x["vezes"] for x in p["gastos"]}
        assert gastos == {"Conversa com a IA": 2, "Leitura de documento por IA": 1}, gastos
        assert p["gastos"][0]["servico"] == "Conversa com a IA"  # mais usado primeiro
        assert len(p["ultimos"]) == 3

    def test_pacote_vencido(self, env):
        d = requests.get(f"{API}/office/creditos/extrato", headers=env["H"], timeout=30).json()
        p = next(x for x in d["pacotes"] if x["grant_id"] == env["g"][1])
        assert p["situacao"] == "vencido" and p["restam"] == 0 and p["vence_em_dias"] is None
        assert p["gastos"] == [{"servico": "Leitura de documento por IA", "vezes": 2}]

    def test_pacote_esgotado(self, env):
        d = requests.get(f"{API}/office/creditos/extrato", headers=env["H"], timeout=30).json()
        p = next(x for x in d["pacotes"] if x["grant_id"] == env["g"][2])
        assert p["situacao"] == "esgotado" and p["restam"] == 0 and p["usados"] == 5
        assert p["gastos"] == [{"servico": "Conversa com a IA", "vezes": 5}]

    def test_apoio_403(self, env):
        r = requests.get(f"{API}/office/creditos/extrato", headers=env["HA"], timeout=30)
        assert r.status_code == 403, r.text

    def test_sem_auth_401(self, env):
        r = requests.get(f"{API}/office/creditos/extrato", timeout=30)
        assert r.status_code in (401, 403)


class TestUsuarioExtra:
    def test_seats_owner(self, env):
        r = requests.get(f"{API}/office/seats", headers=env["H"], timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["pode_gerir"] is True and isinstance(d["limite"], int) and d["preco_assento_extra"] > 0

    def test_seats_apoio_nao_gere(self, env):
        r = requests.get(f"{API}/office/seats", headers=env["HA"], timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["pode_gerir"] is False

    def test_order_3_assentos(self, env):
        preco = requests.get(f"{API}/office/seats", headers=env["H"], timeout=30).json()["preco_assento_extra"]
        r = requests.post(f"{API}/office/billing/orders", headers=env["H"], json={"assentos_extra": 3, "periodicidade": "mensal", "forma": "UNDEFINED"}, timeout=30)
        assert r.status_code == 200, r.text
        o = r.json()
        assert o["status"] == "aguardando_pagamento"
        ass = [i for i in o["itens"] if i["codigo"] == "assento"]
        assert len(ass) == 3 and len(o["itens"]) == 3
        assert all(i["valor"] == preco for i in ass), (preco, ass)
        assert abs(o["total"] - 3 * preco) < 0.01
        db_o = db.billing_orders.find_one({"order_id": o["order_id"]}, {"_id": 0})
        assert db_o and db_o["office_id"] == env["oid"] and db_o["status"] == "aguardando_pagamento"
        sub = db.subscriptions.find_one({"office_id": env["oid"]}) or {}
        assert not sub.get("assentos_extra")  # não paga: nada liberado

    def test_order_apoio_403(self, env):
        r = requests.post(f"{API}/office/billing/orders", headers=env["HA"], json={"assentos_extra": 1, "periodicidade": "mensal", "forma": "UNDEFINED"}, timeout=30)
        assert r.status_code == 403, r.text

    def test_order_limites(self, env):
        r = requests.post(f"{API}/office/billing/orders", headers=env["H"], json={"assentos_extra": 51, "periodicidade": "mensal", "forma": "UNDEFINED"}, timeout=30)
        assert r.status_code == 422
        r = requests.post(f"{API}/office/billing/orders", headers=env["H"], json={"assentos_extra": 0, "periodicidade": "mensal", "forma": "UNDEFINED"}, timeout=30)
        assert r.status_code == 400 and "pedido_vazio" in r.text
