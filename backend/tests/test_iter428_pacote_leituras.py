# iter428: Pacote de Leituras — GET /api/espaco/leituras e /api/me/leituras com 'pacotes'/'avulsos'; compra POST /api/office/billing/orders {pacote_usos}
import os, uuid
from datetime import datetime, timedelta, timezone
import jwt, pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ['EXPO_PUBLIC_BACKEND_URL'].rstrip('/') + "/api"
DB = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
S = {"users": [], "offices": [], "orders": [], "pedidos": []}


def _user(perfil="escritorio"):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i428{uuid.uuid4().hex[:6]}"
    DB.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_i428", "role": "patient", "created_at": now,
                         "perfil_inicial": perfil, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    S["users"].append(uid)
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, tok, {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def _office(h, name, kind="escritorio"):
    r = requests.post(f"{API}/offices", headers=h, json={"name": name, "kind": kind}, timeout=30)
    assert r.status_code in (200, 201), r.text
    oid = r.json()["office_id"]; S["offices"].append(oid)
    a = requests.post(f"{API}/espacos/ativo", headers=h, json={"office_id": oid}, timeout=30)
    assert a.status_code == 200, a.text[:300]
    return oid


def _esgotar(oid, n=8):
    now = datetime.now(timezone.utc)
    DB.consumos.insert_many([{"office_id": oid, "key": f"leitura:TEST_i428_{uuid.uuid4().hex[:8]}", "servico": "leitura:TEST", "creditos": 0,
                              "status": "ilimitado", "custo_normal": 1 if i % 20 == 0 else 0, "at": now} for i in range(n * 20)])


@pytest.fixture(scope="module")
def E():
    uid, tok, h = _user()
    oid = _office(h, "TEST_i428 Juridico")
    DB.subscriptions.update_one({"office_id": oid}, {"$set": {"ilimitado": True, "status": "ativa", "plano": "ilim_escritorio", "TEST_i428": True}}, upsert=True)
    yield {"uid": uid, "tok": tok, "h": h, "oid": oid}
    for o in S["orders"]:
        DB.billing_orders.delete_one({"order_id": o})
    for p in S["pedidos"]:
        DB.servico_pedidos.delete_one({"pedido_id": p})
    for u in S["users"]:
        for col in ("motor_resultados", "consultas", "motor_consultas", "assento_presenca", "acesso_espaco_log", "notifications", "user_sessions", "ilim_pf_usos"):
            DB[col].delete_many({"user_id": u})
        DB.servico_pedidos.delete_many({"user_id": u})
    for o in S["offices"]:
        for col in ("office_members", "office_invites", "consumos", "motor_resultados", "motor_consultas", "credit_grants", "billing_orders"):
            DB[col].delete_many({"office_id": o})
        DB.subscriptions.delete_many({"office_id": o})
        DB.offices.delete_one({"office_id": o})
    DB.users.delete_many({"user_id": {"$in": S["users"]}})


class TestEspacoLeiturasPacotes:
    def test_assinante_tem_pacotes(self, E):
        d = requests.get(f"{API}/espaco/leituras", headers=E["h"], timeout=30).json()
        assert d["assinatura"] is True and d["isento"] is False and d["avulsos"] == 0
        assert isinstance(d["pacotes"], list) and len(d["pacotes"]) >= 1
        for p in d["pacotes"]:
            assert isinstance(p["creditos"], int) and float(p["valor"]) > 0 and "desconto_pct" in p
        assert [p["creditos"] for p in d["pacotes"]][:4] == [5, 10, 20, 50]

    def test_esgotado(self, E):
        _esgotar(E["oid"])
        d = requests.get(f"{API}/espaco/leituras", headers=E["h"], timeout=30).json()
        assert d["creditos_usados"] >= 8 and d["creditos_restantes"] == 0 and d["restam_no_credito"] == 0 and d["avulsos"] == 0, d

    def test_pacote_invalido_400(self, E):
        r = requests.post(f"{API}/office/billing/orders", headers=E["h"], json={"pacote_usos": 7, "periodicidade": "mensal", "forma": "UNDEFINED"}, timeout=30)
        assert r.status_code == 400 and "pacote_usos_invalido" in r.text

    def test_comprar_pacote_cria_pedido(self, E):
        r = requests.post(f"{API}/office/billing/orders", headers=E["h"], json={"pacote_usos": 5, "periodicidade": "mensal", "forma": "UNDEFINED"}, timeout=30)
        assert r.status_code == 200, r.text[:300]
        o = r.json(); S["orders"].append(o["order_id"])
        assert o["status"] == "aguardando_pagamento" and o["total"] == 25.0  # sem CPF: sem cobrança no Asaas
        assert any(i["codigo"] == "pacote_usos" and i["usos"] == 5 for i in o["itens"])
        assert DB.billing_orders.find_one({"order_id": o["order_id"]}) is not None
        d = requests.get(f"{API}/espaco/leituras", headers=E["h"], timeout=30).json()
        assert d["avulsos"] == 0  # pedido não pago não libera nada

    def test_pacote_grant_vira_avulsos(self, E):
        now = datetime.now(timezone.utc)
        DB.credit_grants.insert_one({"grant_id": f"TEST_i428_{uuid.uuid4().hex[:6]}", "office_id": E["oid"], "tipo": "pacote", "quantidade": 5, "concedido": 5,
                                     "ativo": True, "expira_em": now + timedelta(days=30), "at": now})
        d = requests.get(f"{API}/espaco/leituras", headers=E["h"], timeout=30).json()
        assert d["avulsos"] == 5
        DB.credit_grants.delete_many({"office_id": E["oid"], "grant_id": {"$regex": "^TEST_i428_"}})

    def test_usos_extras_vira_avulsos(self, E):
        DB.subscriptions.update_one({"office_id": E["oid"]}, {"$set": {"usos_extras": 3}})
        try:
            d = requests.get(f"{API}/espaco/leituras", headers=E["h"], timeout=30).json()
            assert d["avulsos"] == 3, f"usos_extras ignorado (projeção não inclui o campo): {d['avulsos']}"
        finally:
            DB.subscriptions.update_one({"office_id": E["oid"]}, {"$unset": {"usos_extras": ""}})


class TestMeLeiturasPacotes:
    def test_consumidor_assinante_pacotes(self, E):
        uid, _, h = _user("consumidor")
        pid = f"sp_TEST_i428{uuid.uuid4().hex[:6]}"; S["pedidos"].append(pid)
        now = datetime.now(timezone.utc)
        DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": uid, "slug": "ilimitado-consumidor", "plano": "ilim_consumidor", "status": "pago",
                                       "paid_at": now, "pago_ate": now + timedelta(days=30), "created_at": now})
        d = requests.get(f"{API}/me/leituras", headers=h, timeout=30).json()
        assert d["assinatura"] is True and d["avulsos"] == 0 and d["isento"] is False
        assert len(d["pacotes"]) >= 1 and all("creditos" in p and "valor" in p and "desconto_pct" in p for p in d["pacotes"])
        assert d["creditos_limite"] == 5

    def test_consumidor_sem_assinatura_sem_pacotes(self):
        _, _, h = _user("consumidor")
        d = requests.get(f"{API}/me/leituras", headers=h, timeout=30).json()
        assert d["assinatura"] is False and d["pacotes"] == []

    def test_sem_token_401(self):
        assert requests.get(f"{API}/espaco/leituras", timeout=30).status_code == 401
        assert requests.post(f"{API}/office/billing/orders", json={"pacote_usos": 5}, timeout=30).status_code == 401
