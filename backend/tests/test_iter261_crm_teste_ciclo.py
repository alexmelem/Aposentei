# iter261: teste grátis do CRM (7 dias, uma vez por espaço) + estado do CRM + crm_ctx durante/depois do teste
import os
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
OWNER = {"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}
OFF = "of_a9afc3c07a08"

pytestmark = pytest.mark.xdist_group("iter261")


@pytest.fixture(scope="module")
def db():
    c = MongoClient(os.environ["MONGO_URL"])
    d = c[os.environ["DB_NAME"]]
    prev = (d.offices.find_one({"office_id": OFF}, {"_id": 0, "crm_teste_ate": 1}) or {}).get("crm_teste_ate")
    d.offices.update_one({"office_id": OFF}, {"$unset": {"crm_teste_ate": ""}})
    yield d
    d.offices.update_one({"office_id": OFF}, {"$unset": {"crm_teste_ate": ""}})
    d.subscriptions.delete_many({"office_id": OFF, "order_id": {"$regex": "^TEST_iter261"}})
    c.close()


@pytest.fixture(scope="module")
def owner(db):
    r = requests.post(f"{API}/auth/login", json=OWNER, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login dono falhou {r.status_code}")
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {r.json()['session_token']}"})
    return s


@pytest.fixture(scope="module")
def membro(db):
    """TEST_ usuário com vínculo ativo (advogado, não-proprietário) no escritório."""
    uid = f"user_TEST{uuid.uuid4().hex[:10]}"
    email = f"test_iter261_{uuid.uuid4().hex[:6]}@exemplo.com"
    db.users.insert_one({"user_id": uid, "email": email, "name": "TEST_ membro 261", "role": "advogado",
                         "password_hash": bcrypt.hashpw(b"Teste123!", bcrypt.gensalt()).decode(), "created_at": datetime.now(timezone.utc)})
    db.office_members.insert_one({"office_id": OFF, "user_id": uid, "email": email, "role": "advogado", "status": "ativo",
                                  "created_at": datetime.now(timezone.utc)})
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": "Teste123!"}, timeout=30)
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {r.json()['session_token']}"})
    yield s
    db.office_members.delete_one({"office_id": OFF, "user_id": uid})
    db.users.delete_one({"user_id": uid})


def _estado(s):
    r = s.get(f"{API}/office/crm/estado", timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


# Fluxo sequencial (ordem importa)
class TestCrmTeste:
    def test_01_estado_antes(self, owner):
        e = _estado(owner)
        assert e["office_id"] == OFF
        assert e["ativo"] is False and e["teste_disponivel"] is True and e["teste"] is False and e["teste_ate"] is None
        assert e["pode"] is True

    def test_02_crm_rota_402_antes(self, owner):
        r = owner.get(f"{API}/office/crm/funil", timeout=30)
        assert r.status_code == 402 and r.json().get("detail") == "crm_plano", r.text

    def test_03_nao_dono_403(self, membro):
        r = membro.post(f"{API}/office/crm/teste", timeout=30)
        assert r.status_code == 403, r.text
        assert r.json().get("detail") == "so_proprietario"
        e = _estado(membro)
        assert e["pode"] is False and e["teste_disponivel"] is True

    def test_04_dono_comeca_teste(self, owner):
        r = owner.post(f"{API}/office/crm/teste", timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["ok"] is True
        ate = datetime.fromisoformat(d["ate"].replace("Z", "+00:00"))
        if ate.tzinfo is None:
            ate = ate.replace(tzinfo=timezone.utc)
        delta = ate - datetime.now(timezone.utc)
        assert timedelta(days=6, hours=23) < delta <= timedelta(days=7, minutes=1), delta

    def test_05_estado_durante(self, owner):
        e = _estado(owner)
        assert e["ativo"] is True and e["nivel"] == "Teste grátis" and e["teste"] is True
        assert e["teste_ate"] and e["teste_disponivel"] is False

    def test_06_crm_rota_200_durante(self, owner, membro):
        assert owner.get(f"{API}/office/crm/funil", timeout=30).status_code == 200
        assert membro.get(f"{API}/office/crm/funil", timeout=30).status_code == 200  # equipe também usa durante o teste

    def test_07_segunda_vez_409_ja_liberado(self, owner):
        r = owner.post(f"{API}/office/crm/teste", timeout=30)
        assert r.status_code == 409 and r.json().get("detail") == "crm_ja_liberado", r.text

    def test_08_vencido(self, owner, db):
        db.offices.update_one({"office_id": OFF}, {"$set": {"crm_teste_ate": datetime.now(timezone.utc) - timedelta(hours=1)}})
        e = _estado(owner)
        assert e["ativo"] is False and e["teste_disponivel"] is False and e["teste"] is False and e["teste_ate"]
        r = owner.get(f"{API}/office/crm/funil", timeout=30)
        assert r.status_code == 402 and r.json().get("detail") == "crm_plano"
        r = owner.post(f"{API}/office/crm/teste", timeout=30)
        assert r.status_code == 409 and r.json().get("detail") == "crm_teste_usado", r.text

    def test_09_inter_ativo_409(self, owner, db):
        db.offices.update_one({"office_id": OFF}, {"$unset": {"crm_teste_ate": ""}})
        now = datetime.now(timezone.utc)
        for plano in ("ilim_escritorio_inter", "ilim_escritorio_pro"):
            db.subscriptions.insert_one({"office_id": OFF, "order_id": f"TEST_iter261_{plano}", "plano": plano, "status": "ativa", "ilimitado": True,
                                         "periodicidade": "mensal", "ciclo_inicio": now, "pago_ate": now + timedelta(days=30)})
            r = owner.post(f"{API}/office/crm/teste", timeout=30)
            assert r.status_code == 409 and r.json().get("detail") == "crm_ja_liberado", (plano, r.text)
            e = _estado(owner)
            assert e["ativo"] is True and e["teste"] is False and e["teste_disponivel"] is False
            db.subscriptions.delete_one({"order_id": f"TEST_iter261_{plano}"})
        assert (db.offices.find_one({"office_id": OFF}, {"_id": 0, "crm_teste_ate": 1}) or {}).get("crm_teste_ate") is None

    def test_10_basico_ativo_pode_testar(self, owner, db):
        now = datetime.now(timezone.utc)
        db.subscriptions.insert_one({"office_id": OFF, "order_id": "TEST_iter261_basico", "plano": "ilim_escritorio", "status": "ativa", "ilimitado": True,
                                     "periodicidade": "mensal", "ciclo_inicio": now, "pago_ate": now + timedelta(days=30)})
        try:
            e = _estado(owner)
            assert e["ativo"] is False and e["teste_disponivel"] is True
            r = owner.post(f"{API}/office/crm/teste", timeout=30)
            assert r.status_code == 200, r.text
            assert _estado(owner)["nivel"] == "Teste grátis"
        finally:
            db.subscriptions.delete_one({"order_id": "TEST_iter261_basico"})
            db.offices.update_one({"office_id": OFF}, {"$unset": {"crm_teste_ate": ""}})

    def test_11_billing_periodicidade(self, owner, db):
        now = datetime.now(timezone.utc)
        db.subscriptions.insert_one({"office_id": OFF, "order_id": "TEST_iter261_bill", "plano": "ilim_escritorio", "status": "ativa", "ilimitado": True,
                                     "periodicidade": "mensal", "ciclo_inicio": now, "pago_ate": now + timedelta(days=30)})
        try:
            b = owner.get(f"{API}/office/billing", timeout=30).json()
            assert b["assinatura"]["periodicidade"] == "mensal" and b["assinatura"]["status"] == "ativa"
        finally:
            db.subscriptions.delete_one({"order_id": "TEST_iter261_bill"})
