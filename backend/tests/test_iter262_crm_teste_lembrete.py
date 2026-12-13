# iter262: lembrete do fim do teste grátis do CRM (_crm_teste_lembrar) + GET /api/notifications com url/botao
import asyncio
import os
import sys
from datetime import datetime, timedelta, timezone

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
URL = f"/planos?nivel=inter&office={OFF}"

pytestmark = pytest.mark.xdist_group("iter261")  # mesmo escritório do iter261: nunca em paralelo


@pytest.fixture(scope="module")
def db():
    c = MongoClient(os.environ["MONGO_URL"])
    d = c[os.environ["DB_NAME"]]
    d.offices.update_one({"office_id": OFF}, {"$set": {"crm_teste_ate": None, "crm_teste_aviso_em": None}})
    yield d
    d.offices.update_one({"office_id": OFF}, {"$set": {"crm_teste_ate": None, "crm_teste_aviso_em": None}})
    d.subscriptions.delete_many({"office_id": OFF, "order_id": {"$regex": "^TEST_iter262"}})
    d.notifications.delete_many({"user_id": DONO_UID[0], "url": URL}) if DONO_UID else None
    c.close()


DONO_UID = []


@pytest.fixture(scope="module")
def dono_uid(db):
    m = db.office_members.find_one({"office_id": OFF, "role": "proprietario", "status": "ativo"}, {"_id": 0, "user_id": 1})
    assert m, "dono não encontrado"
    DONO_UID.append(m["user_id"])
    return m["user_id"]


@pytest.fixture(scope="module")
def runner():
    """Roda server._crm_teste_lembrar() num único event loop (motor fica preso ao loop)."""
    sys.path.insert(0, "/app/backend")
    import server  # noqa
    loop = asyncio.new_event_loop()
    yield lambda: loop.run_until_complete(server._crm_teste_lembrar())
    loop.close()


@pytest.fixture(scope="module")
def owner():
    r = requests.post(f"{API}/auth/login", json=OWNER, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login dono falhou {r.status_code}")
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {r.json()['session_token']}"})
    return s


def _avisos(db, uid):
    return list(db.notifications.find({"user_id": uid, "url": URL}, {"_id": 0}))


class TestLembrete:
    def test_01_fora_da_janela_nao_avisa(self, db, dono_uid, runner):
        db.offices.update_one({"office_id": OFF}, {"$set": {"crm_teste_ate": datetime.now(timezone.utc) + timedelta(days=5), "crm_teste_aviso_em": None}})
        runner()
        assert _avisos(db, dono_uid) == []
        assert db.offices.find_one({"office_id": OFF})["crm_teste_aviso_em"] is None

    def test_02_vencido_nao_avisa(self, db, dono_uid, runner):
        db.offices.update_one({"office_id": OFF}, {"$set": {"crm_teste_ate": datetime.now(timezone.utc) - timedelta(hours=1), "crm_teste_aviso_em": None}})
        runner()
        assert _avisos(db, dono_uid) == []

    def test_03_janela_cria_um_aviso(self, db, dono_uid, runner):
        db.offices.update_one({"office_id": OFF}, {"$set": {"crm_teste_ate": datetime.now(timezone.utc) + timedelta(hours=30), "crm_teste_aviso_em": None}})
        runner()
        av = _avisos(db, dono_uid)
        assert len(av) == 1, av
        a = av[0]
        assert a["botao"] == "Mudar para o Intermediário"
        assert a["kind"] == "billing" and a["read"] is False
        assert "2 dias" in a["title"], a["title"]
        assert db.offices.find_one({"office_id": OFF})["crm_teste_aviso_em"] is not None

    def test_04_segunda_execucao_nao_repete(self, db, dono_uid, runner):
        runner()
        runner()
        assert len(_avisos(db, dono_uid)) == 1

    def test_05_get_notifications_tem_url_botao(self, owner):
        r = owner.get(f"{API}/notifications", timeout=30)
        assert r.status_code == 200
        av = [n for n in r.json() if n.get("url") == URL]
        assert len(av) == 1
        assert av[0]["botao"] == "Mudar para o Intermediário" and "_id" not in av[0]

    def test_06_estado_em_teste(self, owner):
        e = owner.get(f"{API}/office/crm/estado", timeout=30).json()
        assert e["ativo"] is True and e["teste"] is True and e["pode"] is True and e["teste_ate"]

    def test_07_menos_de_24h_diz_1_dia(self, db, dono_uid, runner):
        db.notifications.delete_many({"user_id": dono_uid, "url": URL})
        db.offices.update_one({"office_id": OFF}, {"$set": {"crm_teste_ate": datetime.now(timezone.utc) + timedelta(hours=5), "crm_teste_aviso_em": None}})
        runner()
        av = _avisos(db, dono_uid)
        assert len(av) == 1 and "1 dia" in av[0]["title"] and "dias" not in av[0]["title"], av

    @pytest.mark.parametrize("plano", ["ilim_escritorio_inter", "ilim_escritorio_pro"])
    def test_08_ja_no_inter_pro_pula(self, db, dono_uid, runner, plano):
        db.notifications.delete_many({"user_id": dono_uid, "url": URL})
        now = datetime.now(timezone.utc)
        db.subscriptions.insert_one({"office_id": OFF, "order_id": f"TEST_iter262_{plano}", "plano": plano, "status": "ativa", "ilimitado": True,
                                     "periodicidade": "mensal", "ciclo_inicio": now, "pago_ate": now + timedelta(days=30)})
        try:
            db.offices.update_one({"office_id": OFF}, {"$set": {"crm_teste_ate": now + timedelta(hours=30), "crm_teste_aviso_em": None}})
            runner()
            assert _avisos(db, dono_uid) == []
            assert db.offices.find_one({"office_id": OFF})["crm_teste_aviso_em"] is not None  # marca para não reprocessar
        finally:
            db.subscriptions.delete_one({"order_id": f"TEST_iter262_{plano}"})

    def test_09_basico_avisa(self, db, dono_uid, runner):
        db.notifications.delete_many({"user_id": dono_uid, "url": URL})
        now = datetime.now(timezone.utc)
        db.subscriptions.insert_one({"office_id": OFF, "order_id": "TEST_iter262_basico", "plano": "ilim_escritorio", "status": "ativa", "ilimitado": True,
                                     "periodicidade": "mensal", "ciclo_inicio": now, "pago_ate": now + timedelta(days=30)})
        try:
            db.offices.update_one({"office_id": OFF}, {"$set": {"crm_teste_ate": now + timedelta(hours=30), "crm_teste_aviso_em": None}})
            runner()
            assert len(_avisos(db, dono_uid)) == 1
        finally:
            db.subscriptions.delete_one({"order_id": "TEST_iter262_basico"})
            db.notifications.delete_many({"user_id": dono_uid, "url": URL})
