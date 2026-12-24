# Iter448: link interno da equipe — teste grátis de 30 dias com créditos limitados (perfil todos/escritorio/contabil/empresa)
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
CREATED = {"users": [], "offices": [], "tokens": []}


def mk_user(tag):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i448{tag}{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i448 {tag}", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    CREATED["users"].append(uid)
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, {"Authorization": f"Bearer {tok}"}


def mk_office(H, kind):
    r = requests.post(f"{API}/espacos", headers=H, json={"catalogo": kind, "nome": f"TEST_i448 {kind}"}, timeout=30)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    CREATED["offices"].append(oid)
    return oid


@pytest.fixture(scope="module")
def admin():
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"admin login falhou {r.status_code}")
    d = r.json()
    t = d.get("session_token") or d.get("token")
    return {"Authorization": f"Bearer {t}"}


def link(admin, **kw):
    r = requests.post(f"{API}/admin/teste-links", headers=admin, json=kw, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED["tokens"].append(d["token"])
    assert d["url"].endswith(f"/api/web/teste/{d['token']}")
    return d["token"]


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for oid in CREATED["offices"]:
        for c in ("subscriptions", "office_members", "consumos", "acesso_espaco_log", "credit_grants"):
            db[c].delete_many({"office_id": oid})
        db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_i448"}})
    for uid in CREATED["users"]:
        db.user_sessions.delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid, "name": {"$regex": "^TEST_i448"}})
    db.teste_links.delete_many({"token": {"$in": CREATED["tokens"]}})


ST = {}


class TestAdminLinks:
    def test_admin_only(self):
        _, H = mk_user("nadm")
        r = requests.post(f"{API}/admin/teste-links", headers=H, json={"perfil": "todos", "dias": 30, "creditos": 5}, timeout=30)
        assert r.status_code == 403

    def test_validation(self, admin):
        for body in ({"perfil": "xx", "dias": 30, "creditos": 5}, {"perfil": "todos", "dias": 30, "creditos": 0},
                     {"perfil": "todos", "dias": 30, "creditos": 501}, {"perfil": "todos", "dias": 31, "creditos": 5}):
            r = requests.post(f"{API}/admin/teste-links", headers=admin, json=body, timeout=30)
            assert r.status_code == 422, (body, r.status_code)

    def test_create_and_list(self, admin):
        tok = link(admin, perfil="todos", dias=30, creditos=7, nome="TEST_i448 Convidado")
        ST["todos"] = tok
        rows = requests.get(f"{API}/admin/teste-links", headers=admin, timeout=30).json()["links"]
        row = next(x for x in rows if x["token"] == tok)
        assert row["dias"] == 30 and row["creditos"] == 7 and row["perfil"] == "todos"

    def test_public_view(self, admin):
        d = requests.get(f"{API}/teste/{ST['todos']}", timeout=30).json()
        assert d["dias"] == 30 and d["horas"] == 720 and d["creditos"] == 7 and "todos os perfis" in d["perfil_nome"] and d["usado"] is False
        assert requests.get(f"{API}/teste/naoexiste123", timeout=30).status_code == 404

    def test_dias1_creditos_none(self, admin):
        tok = link(admin, perfil="escritorio", dias=1, creditos=50)
        d = requests.get(f"{API}/teste/{tok}", timeout=30).json()
        assert d["dias"] == 1 and d["horas"] == 24 and d["creditos"] is None
        ST["d1"] = tok


class TestAtivar:
    def test_sem_espaco(self, admin):
        _, H = mk_user("semesp")
        tok = link(admin, perfil="todos", dias=30, creditos=3)
        r = requests.post(f"{API}/teste/{tok}/ativar", headers=H, timeout=30)
        assert r.status_code == 409 and r.json()["detail"] == "crie_o_espaco"

    def test_todos_ativa_todos_espacos(self, admin):
        uid, H = mk_user("todos")
        oids = {k: mk_office(H, k) for k in ("escritorio", "contabil", "empresa")}
        ST.update(uid=uid, H=H, oids=oids)
        r = requests.post(f"{API}/teste/{ST['todos']}/ativar", headers=H, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["espacos"] == 3 and d["dias"] == 30
        for k, oid in oids.items():
            s = db.subscriptions.find_one({"office_id": oid})
            assert s["plano"] == f"teste30_{k}" and s["teste_24h"] is True and s["teste_dias"] == 30 and s["usos_extras"] == 6 and s["status"] == "ativa"
            pa = s["pago_ate"].replace(tzinfo=timezone.utc)
            assert abs((pa - datetime.now(timezone.utc)) - timedelta(days=30)) < timedelta(minutes=5)

    def test_segundo_uso(self, admin):
        r = requests.post(f"{API}/teste/{ST['todos']}/ativar", headers=ST["H"], timeout=30)
        assert r.status_code == 409 and r.json()["detail"] == "link_usado"
        assert requests.get(f"{API}/teste/{ST['todos']}", timeout=30).json()["usado"] is True

    def test_status(self):
        H, oid = ST["H"], ST["oids"]["escritorio"]
        assert requests.post(f"{API}/espacos/ativo", headers=H, json={"office_id": oid}, timeout=30).status_code == 200
        d = requests.get(f"{API}/office/teste-status", headers=H, timeout=30).json()
        print("status", d)
        assert d["em_teste"] and d["ativo"] and d["dias"] == 30 and d["dias_restam"] in (29, 30) and d["creditos_restam"] == 7 and d["creditos"] == 7 and d["acabou"] is False

    def test_status_creditos_acabaram(self):
        H, oid = ST["H"], ST["oids"]["escritorio"]
        db.subscriptions.update_one({"office_id": oid}, {"$set": {"usos_extras": 0}})
        db.consumos.insert_one({"office_id": oid, "key": f"TEST_i448:{uuid.uuid4().hex}", "servico": "TEST", "creditos": 0, "status": "ilimitado", "custo_normal": 1, "at": datetime.now(timezone.utc)})
        d = requests.get(f"{API}/office/teste-status", headers=H, timeout=30).json()
        assert d["creditos_restam"] == 0 and d["acabou"] is True and d["ativo"] is True

    def test_status_expirado(self):
        H, oid = ST["H"], ST["oids"]["contabil"]
        assert requests.post(f"{API}/espacos/ativo", headers=H, json={"office_id": oid}, timeout=30).status_code == 200
        db.subscriptions.update_one({"office_id": oid}, {"$set": {"pago_ate": datetime.now(timezone.utc) - timedelta(hours=1)}})
        d = requests.get(f"{API}/office/teste-status", headers=H, timeout=30).json()
        assert d["ativo"] is False and d["acabou"] is True
        db.subscriptions.update_one({"office_id": oid}, {"$set": {"status": "expirada"}})
        d = requests.get(f"{API}/office/teste-status", headers=H, timeout=30).json()
        assert d["ativo"] is False and d["acabou"] is True

    def test_ja_assinante_skip(self, admin):
        uid, H = mk_user("parcial")
        o1, o2 = mk_office(H, "escritorio"), mk_office(H, "contabil")
        db.subscriptions.insert_one({"office_id": o1, "status": "ativa", "ilimitado": True, "plano": "ilim_escritorio_pro", "pago_ate": datetime.now(timezone.utc) + timedelta(days=20)})
        tok = link(admin, perfil="todos", dias=30, creditos=4)
        d = requests.post(f"{API}/teste/{tok}/ativar", headers=H, timeout=30).json()
        assert d["espacos"] == 1 and d["office_id"] == o2
        assert db.subscriptions.find_one({"office_id": o1})["plano"] == "ilim_escritorio_pro"
        tok2 = link(admin, perfil="todos", dias=30, creditos=4)
        r = requests.post(f"{API}/teste/{tok2}/ativar", headers=H, timeout=30)
        assert r.status_code == 409 and r.json()["detail"] in ("ja_em_teste", "ja_assinante"), r.text

    def test_demo_ja_assinante(self, admin):
        r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "52998224725", "senha": "Revisao2026"}, timeout=30)
        if r.status_code != 200:
            pytest.skip("demo login falhou")
        t = r.json().get("session_token") or r.json().get("token")
        before = list(db.subscriptions.find({"office_id": {"$in": [o["office_id"] for o in db.offices.find({"owner_user_id": r.json()["user"]["user_id"]})]}}, {"_id": 0, "office_id": 1, "plano": 1, "pago_ate": 1}))
        tok = link(admin, perfil="todos", dias=30, creditos=4)
        r2 = requests.post(f"{API}/teste/{tok}/ativar", headers={"Authorization": f"Bearer {t}"}, timeout=30)
        after = list(db.subscriptions.find({"office_id": {"$in": [b["office_id"] for b in before]}}, {"_id": 0, "office_id": 1, "plano": 1, "pago_ate": 1}))
        assert r2.status_code == 409 and r2.json()["detail"] == "ja_assinante", r2.text
        assert before == after

    def test_dias1_comportamento_24h(self, admin):
        uid, H = mk_user("d1")
        oid = mk_office(H, "escritorio")
        d = requests.post(f"{API}/teste/{ST['d1']}/ativar", headers=H, timeout=30).json()
        assert d["dias"] == 1 and d["espacos"] == 1
        s = db.subscriptions.find_one({"office_id": oid})
        assert s["plano"].startswith("ilim_") and s["teste_dias"] == 1
        pa = s["pago_ate"].replace(tzinfo=timezone.utc)
        assert abs((pa - datetime.now(timezone.utc)) - timedelta(hours=24)) < timedelta(minutes=5)
        st = requests.get(f"{API}/office/teste-status", headers=H, timeout=30).json()
        assert st["dias"] == 1 and st["ativo"] and st["acabou"] is False


class TestEmail:
    # e-mail do link: destinatário só pelo campo email do link; to/subject/html extras ignorados
    def test_envio_email(self, admin):
        r = requests.post(f"{API}/admin/teste-links", headers=admin, json={"perfil": "todos", "dias": 30, "creditos": 2, "email": "delivered@resend.dev",
                                                                            "to": "x@evil.com", "subject": "hack", "html": "<form></form>"}, timeout=60)
        assert r.status_code == 200, r.text
        CREATED["tokens"].append(r.json()["token"])
        print("email resp", r.json())
        assert r.json()["enviado"] is True
        assert db.teste_links.find_one({"token": r.json()["token"]})["email"] == "delivered@resend.dev"
