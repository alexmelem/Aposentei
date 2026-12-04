"""Iteration 121: créditos +1/3 e vencimentos, prazo do recurso (30 dias da carta), peça guiada (uma por espécie, sugerir/editar),
revisão do advogado devolvendo a versão final ao cliente. Limpa só o que criou (por id)."""
import asyncio
import json
import os
import subprocess
import sys
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

HERE = os.path.dirname(__file__)
load_dotenv(os.path.join(HERE, "..", ".env"))
load_dotenv(os.path.join(HERE, "..", "..", "frontend", ".env"))
sys.path.insert(0, os.path.join(HERE, ".."))
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
RUN = uuid.uuid4().hex[:6]
ADMIN = ("equipe@inssfacil.com", "EquipeINSS2026")
OWNER = ("test_owner_desat@exemplo.com", "Teste123!")
OWNER_OFFICE = "of_a9afc3c07a08"
CASE = "cs_06b71c845d90"
AI_TIMEOUT = 180
KEEP_ADMIN_PECAS = os.environ.get("KEEP_ADMIN_PECAS") == "1"  # para o teste de UI ver a peça única
C = {"pecas": [], "admin_pecas": [], "users": [], "transf": [], "grants": [], "offices": []}
S = {}
T0 = datetime.now(timezone.utc)


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {email}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}", "X-Superficie": "site"}


def novo_usuario(tag):
    email = f"test_iter121_{tag}_{RUN}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "Teste123!", "name": f"TEST_It121 {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    C["users"].append(d["user"]["user_id"])
    return d["user"]["user_id"], {"Authorization": f"Bearer {d['session_token']}", "X-Superficie": "site"}


@pytest.fixture(scope="module")
def admin():
    return login(*ADMIN)


@pytest.fixture(scope="module")
def owner():
    return login(*OWNER)


@pytest.fixture(scope="module", autouse=True)
def _cleanup():
    yield
    for p in C["pecas"]:
        DB.pecas.delete_one({"peca_id": p})
    if KEEP_ADMIN_PECAS:
        json.dump(C["admin_pecas"], open("/tmp/iter121_admin_pecas.json", "w"))
    else:
        for p in C["admin_pecas"]:
            DB.pecas.delete_one({"peca_id": p})
    for t in C["transf"]:
        DB.transferencias.delete_one({"transf_id": t})
    for g in C["grants"]:
        DB.credit_grants.delete_one({"grant_id": g})
    for oid in C["offices"]:  # office de teste criado só aqui (id único TEST_)
        for coll in ("credit_grants", "invoice_lines", "billing_orders", "subscriptions"):
            DB[coll].delete_many({"office_id": oid})
    for u in C["users"]:
        DB.users.delete_one({"user_id": u})
        DB.prazos.delete_many({"user_id": u})
        DB.notifications.delete_many({"user_id": u})
        DB.user_sessions.delete_many({"user_id": u})
    DB.transferencia_tentativas.delete_many({"office_id": OWNER_OFFICE, "ok": True, "at": {"$gte": T0}})


# ---------------------------------------------------------------- Créditos (unidade, Mongo com office TEST_)
import cobranca as cob  # noqa: E402
from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402


class _ScopedColl:
    def __init__(self, c, oid):
        self._c, self._oid = c, oid

    def find(self, q=None, *a, **k):
        return self._c.find({**(q or {}), "office_id": self._oid}, *a, **k)

    def __getattr__(self, n):
        return getattr(self._c, n)


class _ScopedDB:
    """renovar_anuais percorre todas as assinaturas: aqui só enxerga a do office de teste."""
    def __init__(self, db, oid):
        self._db, self._oid = db, oid

    def __getattr__(self, n):
        c = self._db[n]
        return _ScopedColl(c, self._oid) if n == "subscriptions" else c

    def __getitem__(self, n):
        return getattr(self, n)


def arun(fn):
    async def go():
        cli = AsyncIOMotorClient(os.environ["MONGO_URL"])
        try:
            return await fn(cli[os.environ["DB_NAME"]])
        finally:
            cli.close()
    return asyncio.run(go())


def office_teste():
    oid = f"TEST_of_it121_{uuid.uuid4().hex[:8]}"
    C["offices"].append(oid)
    return oid


async def _pedido(db, oid, plano, per):
    order_id = f"TEST_bo_{uuid.uuid4().hex[:8]}"
    await db.billing_orders.insert_one({"order_id": order_id, "office_id": oid, "itens": cob.montar_itens(plano, per, False, False, 0, 0), "total": 0,
                                        "status": "aguardando_pagamento", "created_at": cob.now()})
    o = await cob.pagar_pedido(db, order_id)
    return o


def _gd(x):
    return x if x.tzinfo else x.replace(tzinfo=timezone.utc)


class TestCreditos:
    def test_planos_mais_um_terco(self):
        assert [(cob.PLANOS[k]["creditos"], cob.PLANOS[k]["casos"]) for k in ("escritorio", "pro", "multi")] == [(67, 6), (134, 13), (267, 26)]

    def test_creditos_ciclo_anual(self):
        assert [cob.creditos_ciclo(k, "anual") for k in ("escritorio", "pro", "multi")] == [78, 155, 308]
        assert [cob.creditos_ciclo(k, "mensal") for k in ("escritorio", "pro", "multi")] == [67, 134, 267]

    def test_mensal_vence_30d_e_encerra_anterior(self):
        oid = office_teste()

        async def f(db):
            o1 = await _pedido(db, oid, "escritorio", "mensal")
            g1 = await db.credit_grants.find_one({"office_id": oid, "origem": f"{o1['order_id']}:0:1"})
            assert g1["quantidade"] == 67 and g1["ativo"] is True
            assert abs((_gd(g1["expira_em"]) - _gd(o1["paid_at"])) - timedelta(days=30)) < timedelta(seconds=2)
            o2 = await _pedido(db, oid, "escritorio", "mensal")
            g1b = await db.credit_grants.find_one({"grant_id": g1["grant_id"]})
            g2 = await db.credit_grants.find_one({"office_id": oid, "origem": f"{o2['order_id']}:0:1"})
            assert g1b["ativo"] is False and g1b["encerrado_por"] == g2["grant_id"]
            s = await cob.saldo(db, oid)
            assert s["total"] == 67 and len(s["vencimentos"]) == 1
        arun(f)

    def test_anual_vence_60d_e_nao_encerra(self):
        oid = office_teste()

        async def f(db):
            o1 = await _pedido(db, oid, "pro", "anual")
            g1 = await db.credit_grants.find_one({"office_id": oid, "origem": f"{o1['order_id']}:0:1"})
            assert g1["quantidade"] == 155
            assert abs((_gd(g1["expira_em"]) - _gd(o1["paid_at"])) - timedelta(days=60)) < timedelta(seconds=2)
            await _pedido(db, oid, "pro", "anual")
            assert (await db.credit_grants.find_one({"grant_id": g1["grant_id"]}))["ativo"] is True
            s = await cob.saldo(db, oid)
            assert s["total"] == 310 and len(s["vencimentos"]) == 2
        arun(f)

    def test_renovar_anuais_nao_encerra(self):
        oid = office_teste()

        async def f(db):
            o1 = await _pedido(db, oid, "multi", "anual")
            await db.subscriptions.update_one({"office_id": oid}, {"$set": {"ciclo_inicio": cob.now() - timedelta(days=31)}})
            n = await cob.renovar_anuais(_ScopedDB(db, oid))
            assert n == 1
            gs = await db.credit_grants.find({"office_id": oid, "tipo": "plano", "ativo": True}, {"_id": 0}).to_list(10)
            assert len(gs) == 2 and sorted(g["quantidade"] for g in gs) == [308, 308]
            g2 = next(g for g in gs if g["origem"] == f"{o1['order_id']}:0:2")
            assert abs(_gd(g2["expira_em"]) - (cob.now() + timedelta(days=60))) < timedelta(seconds=30)
            assert await cob.renovar_anuais(_ScopedDB(db, oid)) == 0  # idempotente no mesmo ciclo
        arun(f)

    def test_debitar_gasta_o_que_vence_antes(self):
        oid = office_teste()

        async def f(db):
            t = cob.now()
            late = await cob.conceder(db, oid, "plano", 50, 10, "TEST_late", expira_em=t + timedelta(days=50), encerra_anterior=False)
            soon = await cob.conceder(db, oid, "plano", 50, 10, "TEST_soon", expira_em=t + timedelta(days=5), encerra_anterior=False)
            gid = await cob.debitar(db, oid, 10)
            assert gid == soon["grant_id"], (gid, soon["grant_id"], late["grant_id"])
            s = await cob.saldo(db, oid)
            assert s["vence_em_7_dias"] == 40 and s["vencimentos"][0]["grant_id"] == soon["grant_id"]
        arun(f)


class TestBillingEndpoint:
    def test_billing_vencimentos(self, owner):
        gid = f"gr_TEST_it121_{RUN}"
        C["grants"].append(gid)
        DB.credit_grants.insert_one({"grant_id": gid, "office_id": OWNER_OFFICE, "tipo": "pacote", "prioridade": 2, "concedido": 5, "bonus": 0, "quantidade": 5,
                                     "valor_pago": 0.0, "origem": f"TEST_{RUN}", "ativo": True, "expira_em": datetime.now(timezone.utc) + timedelta(days=3),
                                     "paid_at": datetime.now(timezone.utc), "at": datetime.now(timezone.utc)})
        r = requests.get(f"{BASE}/office/billing", headers=owner, timeout=30)
        assert r.status_code == 200, r.text
        s = r.json()["saldo"]
        assert isinstance(s["vencimentos"], list) and any(v["grant_id"] == gid for v in s["vencimentos"])
        assert s["vence_em_7_dias"] >= 5
        assert r.json()["catalogo"]["planos"]["pro"]["casos"] == 13


# ---------------------------------------------------------------- Prazo do recurso
class TestPrazo:
    def test_fluxo_prazo(self):
        uid, h = novo_usuario("prazo")
        S["prazo_uid"] = uid
        r = requests.get(f"{BASE}/prazos/recurso", headers=h, timeout=30)
        assert r.status_code == 200 and r.json() == {"prazo": None}, r.text
        hoje = datetime.now(timezone(timedelta(hours=-3))).date()
        d = hoje - timedelta(days=25)
        r = requests.post(f"{BASE}/prazos/recurso", json={"data_carta": d.isoformat()}, headers=h, timeout=30)
        assert r.status_code == 200, r.text
        p = r.json()["prazo"]
        assert p["prazo_ate"] == (d + timedelta(days=30)).isoformat() and p["dias_restantes"] == 5
        assert p["urgente"] is True and p["vencido"] is False and "faltam 5 dias" in p["texto"] and p["origem"] == "informado"
        r = requests.get(f"{BASE}/prazos/recurso", headers=h, timeout=30)
        assert r.json()["prazo"]["dias_restantes"] == 5

    def test_nao_urgente_e_vencido(self):
        _, h = novo_usuario("prazo2")
        hoje = datetime.now(timezone(timedelta(hours=-3))).date()
        p = requests.post(f"{BASE}/prazos/recurso", json={"data_carta": (hoje - timedelta(days=5)).isoformat()}, headers=h, timeout=30).json()["prazo"]
        assert p["dias_restantes"] == 25 and p["urgente"] is False
        p = requests.post(f"{BASE}/prazos/recurso", json={"data_carta": (hoje - timedelta(days=40)).isoformat()}, headers=h, timeout=30).json()["prazo"]
        assert p["vencido"] is True and p["urgente"] is False and p["dias_restantes"] == -10

    def test_data_futura_e_formato_422(self):
        _, h = novo_usuario("prazo3")
        fut = (date.today() + timedelta(days=3)).isoformat()
        assert requests.post(f"{BASE}/prazos/recurso", json={"data_carta": fut}, headers=h, timeout=30).status_code == 422
        assert requests.post(f"{BASE}/prazos/recurso", json={"data_carta": "10/12/2026"}, headers=h, timeout=30).status_code == 422
        assert requests.post(f"{BASE}/prazos/recurso", json={"data_carta": "2026-02-30"}, headers=h, timeout=30).status_code == 422

    def test_sem_auth_401(self):
        assert requests.get(f"{BASE}/prazos/recurso", timeout=30).status_code in (401, 403)

    def test_avisar_uma_vez_por_marco(self):
        uid = S.get("prazo_uid") or pytest.skip("sem usuário do prazo")
        r = subprocess.run([sys.executable, os.path.join(HERE, "iter121_prazo_avisar_run.py")], capture_output=True, text=True, timeout=120, cwd=os.path.join(HERE, ".."))
        assert r.returncode == 0, r.stderr[-2000:]
        assert DB.prazos.find_one({"user_id": uid})["avisos"] == [5]
        n = list(DB.notifications.find({"user_id": uid, "kind": "prazo"}, {"_id": 0}))
        assert len(n) == 1 and n[0]["title"] == "Prazo do recurso", n


# ---------------------------------------------------------------- Peça guiada (admin isento) — 3 chamadas de IA
class TestPecaGuiada:
    def test_gera_recurso_guiado(self, admin):
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "relato": "TEST_ Pedi aposentadoria por idade em 2025 e o INSS negou por falta de carência."},
                          headers=admin, timeout=AI_TIMEOUT)
        if r.status_code == 409:
            pytest.skip("admin já tem recurso_guiado (peca_ja_gerada) de outra execução")
        if r.status_code == 422 and "G2" in r.text:
            pytest.skip("G2: documento obrigatório pendente")
        assert r.status_code == 200, r.text
        d = r.json()
        C["admin_pecas"].append(d["peca_id"])
        S["guiada"] = d
        assert d["tipo"] == "recurso_guiado" and d["base_peca_id"] is None
        assert "assessor" in (d.get("aviso") or "").lower(), d.get("aviso")
        assert len(d["secoes"]) >= 3 and "fatos" not in d

    def test_segunda_igual_409(self, admin):
        S.get("guiada") or pytest.skip("sem peça")
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa"}, headers=admin, timeout=60)
        assert r.status_code == 409 and r.json()["detail"] == "peca_ja_gerada", r.text

    def test_outra_especie_200(self, admin):
        S.get("guiada") or pytest.skip("sem peça")
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "especie": "aposentadoria especial"}, headers=admin, timeout=AI_TIMEOUT)
        assert r.status_code == 200, r.text
        d = r.json()
        C["admin_pecas"].append(d["peca_id"])
        assert d["especie_chave"] == "aposentadoria especial" and d["tipo"] == "recurso_guiado"
        r = requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa", "especie": "Aposentadoria  ESPECIAL"}, headers=admin, timeout=60)
        assert r.status_code == 409

    def test_sugerir_nao_grava(self, admin):
        p = S.get("guiada") or pytest.skip("sem peça")
        antes = DB.pecas.count_documents({"user_id": p["user_id"]})
        r = requests.post(f"{BASE}/pecas/{p['peca_id']}/sugerir", json={"indice": 0, "orientacao": "Destaque que trabalhei 16 anos com carteira assinada."},
                          headers=admin, timeout=AI_TIMEOUT)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["titulo"] == p["secoes"][0]["titulo"] and isinstance(d["paragrafos"], list) and d["paragrafos"] and all(isinstance(x, str) for x in d["paragrafos"])
        assert DB.pecas.count_documents({"user_id": p["user_id"]}) == antes
        assert requests.post(f"{BASE}/pecas/{p['peca_id']}/sugerir", json={"indice": 19}, headers=admin, timeout=30).status_code == 404

    def test_editar_nova_versao(self, admin):
        p = S.get("guiada") or pytest.skip("sem peça")
        secoes = [{"titulo": s["titulo"], "paragrafos": s["paragrafos"]} for s in p["secoes"]]
        secoes[0]["paragrafos"] = ["TEST_ Texto escrito pelo titular."]
        r = requests.post(f"{BASE}/pecas/{p['peca_id']}/editar", json={"secoes": secoes, "pendencias": ["TEST_ juntar CTPS"]}, headers=admin, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        C["admin_pecas"].append(d["peca_id"])
        assert d["base_peca_id"] == p["peca_id"] and d["editado_pelo_titular"] is True and d["tipo"] == "recurso_guiado"
        assert d["secoes"][0]["paragrafos"] == ["TEST_ Texto escrito pelo titular."]
        lst = requests.get(f"{BASE}/pecas", headers=admin, timeout=30).json()
        assert any(x["peca_id"] == d["peca_id"] for x in lst)
        # versão editada não conta como peça nova: a mesma espécie continua bloqueada (409) e não abre outra
        assert requests.post(f"{BASE}/pecas", json={"slug": "recurso-negativa"}, headers=admin, timeout=60).status_code == 409


# ---------------------------------------------------------------- Revisão do advogado
class TestRevisaoAdvogado:
    def test_peca_escritorio_nova_versao(self, owner):
        pid = f"pc_TEST_of_{RUN}"
        C["pecas"].append(pid)
        DB.pecas.insert_one({"peca_id": pid, "user_id": "user_b97dfe64915f", "office_id": OWNER_OFFICE, "case_id": CASE, "slug": "recurso-negativa", "tipo": "recurso",
                             "versao": 1, "titulo": "TEST_ Recurso", "secoes": [{"titulo": "Fatos", "paragrafos": ["a"]}], "pendencias": [], "aviso": "x",
                             "especie_chave": "nao_informada", "base_peca_id": None, "created_at": datetime.now(timezone.utc)})
        r = requests.post(f"{BASE}/office/pecas/{pid}/revisar", json={"secoes": [{"titulo": "Fatos", "paragrafos": ["TEST_ revisado"]}], "pendencias": []}, headers=owner, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        C["pecas"].append(d["peca"]["peca_id"])
        assert d["peca"]["base_peca_id"] == pid and d["peca"]["revisado_por"] and d["peca"]["secoes"][0]["paragrafos"] == ["TEST_ revisado"]
        assert d["enviada_ao_cliente"] is None and d["peca"]["aviso"] == "Versão revisada pelo advogado."

    def test_revisar_peca_do_cliente_devolve_final(self, owner):
        uid, h = novo_usuario("cli")
        r = requests.post(f"{BASE}/app/casos/meu/transferencia", json={"itens": ["relatorio"], "consentimento": True}, headers=h, timeout=30)
        assert r.status_code == 200, r.text
        tid, cod = r.json()["transf_id"], r.json()["codigo"]
        C["transf"].append(tid)
        r = requests.post(f"{BASE}/office/transferencias/resgatar", json={"codigo": cod}, headers=owner, timeout=30)
        assert r.status_code == 200, r.text
        pid = f"pc_TEST_cli_{RUN}"
        C["pecas"].append(pid)
        DB.pecas.insert_one({"peca_id": pid, "user_id": uid, "office_id": None, "slug": "recurso-negativa", "tipo": "recurso_guiado", "versao": 1,
                             "titulo": "TEST_ Recurso guiado", "secoes": [{"titulo": "Fatos", "paragrafos": ["original"]}], "pendencias": [], "aviso": "x",
                             "fatos": "segredo", "especie_chave": "nao_informada", "base_peca_id": None, "created_at": datetime.now(timezone.utc)})
        r = requests.get(f"{BASE}/office/transferencias/{tid}", headers=owner, timeout=30)
        assert r.status_code == 200, r.text
        pcs = r.json().get("pecas") or []
        assert any(x["peca_id"] == pid for x in pcs) and all("fatos" not in x for x in pcs)
        # sem transf_id a peça do cliente não é do escritório
        assert requests.post(f"{BASE}/office/pecas/{pid}/revisar", json={"secoes": [{"titulo": "Fatos", "paragrafos": ["x"]}]}, headers=owner, timeout=30).status_code == 404
        r = requests.post(f"{BASE}/office/pecas/{pid}/revisar", json={"secoes": [{"titulo": "Fatos", "paragrafos": ["TEST_ versão do advogado"]}], "pendencias": [], "transf_id": tid},
                          headers=owner, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        env = d["enviada_ao_cliente"]
        assert env and env["final"] is True and env["base_peca_id"] == pid and d["peca"] is None
        C["pecas"].append(env["peca_id"])
        lst = requests.get(f"{BASE}/pecas", headers=h, timeout=30).json()
        top = next(x for x in lst if x["peca_id"] == env["peca_id"])
        assert top["final"] is True and top["secoes"][0]["paragrafos"] == ["TEST_ versão do advogado"] and top["revisado_por"]
        t = DB.transferencias.find_one({"transf_id": tid})
        assert any(dv.get("peca_id") == env["peca_id"] for dv in t["devolutivas"])
        assert DB.notifications.count_documents({"user_id": uid, "title": "Sua peça foi revisada pelo advogado"}) == 1
        # a versão final não bloqueia nem conta como peça nova (base_peca_id preenchido)
        assert DB.pecas.find_one({"peca_id": env["peca_id"]})["base_peca_id"] == pid

    def test_revisar_sem_auth(self):
        assert requests.post(f"{BASE}/office/pecas/x/revisar", json={"secoes": [{"titulo": "a", "paragrafos": []}]}, timeout=30).status_code in (401, 403)
