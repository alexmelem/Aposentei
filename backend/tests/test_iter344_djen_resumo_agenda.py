# Iter344: DJEN resumo do dia (novas_hoje em GET /office/djen) e campos prazo_vence/nova_hoje em GET /office/djen/publicacoes.
# Requer: python /app/backend/tests/ui_setup_iter341_djen.py setup (gera /tmp/iter341.json)
import json
import os
import uuid
from datetime import date, datetime, time, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SP = timezone(timedelta(hours=-3))


@pytest.fixture(scope="module")
def st():
    if not os.path.exists("/tmp/iter341.json"):
        pytest.skip("rode ui_setup_iter341_djen.py setup")
    return json.load(open("/tmp/iter341.json"))


def H(tok, oid=None):
    h = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
    if oid:
        h["X-Office-Id"] = oid
    return h


@pytest.fixture(scope="module")
def dono(st):
    h = H(st["escritorio"]["token"], st["escritorio"]["office_id"])
    r = requests.post(f"{API}/office/djen/oabs", headers=h, json={"numero": "123456", "uf": "SP", "apelido": "TEST_ Fulano"}, timeout=30)
    assert r.status_code == 200, r.text
    return h


@pytest.fixture(scope="module")
def pubs(st, dono):
    """3 publicações TEST_: hoje (em agora), ontem-chegada (em = início do dia SP - 1 min), e uma 'em' exatamente no início do dia SP."""
    oid = st["escritorio"]["office_id"]
    hoje = datetime.now(SP).date()
    ini = datetime.combine(hoje, time.min, tzinfo=SP).astimezone(timezone.utc)
    base = {"processo": "TEST_0001111-22.2026.8.26.0100", "tribunal": "TJSP", "orgao": "1ª Vara", "tipo": "Intimação", "texto": "TEST_ texto",
            "oab": "123456", "uf": "SP", "link": "", "hash": "", "prazo_criado": False, "office_id": oid}
    ids = {k: f"TEST_i344{k}{uuid.uuid4().hex[:6]}" for k in ("nova", "velha", "borda")}
    db.djen_publicacoes.insert_many([
        {**base, "id": ids["nova"], "disponibilizacao": hoje.isoformat(), "em": datetime.now(timezone.utc)},
        {**base, "id": ids["velha"], "disponibilizacao": (hoje - timedelta(days=1)).isoformat(), "em": ini - timedelta(minutes=1)},
        {**base, "id": ids["borda"], "disponibilizacao": hoje.isoformat(), "em": ini},
    ])
    yield ids
    for pid in ids.values():
        db.djen_publicacoes.delete_one({"office_id": oid, "id": pid})
        db.office_crm_tarefas.delete_many({"office_id": oid, "publicacao_id": pid})


def _antes(st):
    return db.djen_publicacoes.count_documents({"office_id": st["escritorio"]["office_id"]})


class TestDjenResumo:
    def test_novas_hoje_conta_so_hoje(self, st, dono, pubs):
        g = requests.get(f"{API}/office/djen", headers=dono, timeout=30)
        assert g.status_code == 200, g.text
        d = g.json()
        assert isinstance(d["novas_hoje"], int)
        oid = st["escritorio"]["office_id"]
        ini = datetime.combine(datetime.now(SP).date(), time.min, tzinfo=SP).astimezone(timezone.utc)
        esperado = db.djen_publicacoes.count_documents({"office_id": oid, "em": {"$gte": ini}})
        assert d["novas_hoje"] == esperado
        assert d["novas_hoje"] >= 2  # nova + borda; velha não entra
        assert d["ativas"] >= 1

    def test_novas_hoje_advogado_convidado(self, st, dono, pubs):
        h = H(st["advogado"]["token"], st["escritorio"]["office_id"])
        r = requests.get(f"{API}/office/djen", headers=h, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["novas_hoje"] >= 2

    @pytest.mark.parametrize("kind", ["contabil", "empresa"])
    def test_outros_espacos_403(self, st, kind):
        h = H(st[kind]["token"], st[kind]["office_id"])
        assert requests.get(f"{API}/office/djen", headers=h, timeout=30).status_code == 403
        assert requests.get(f"{API}/office/djen/publicacoes", headers=h, timeout=30).status_code == 403

    def test_sem_login_401(self, st):
        r = requests.get(f"{API}/office/djen", headers={"X-Office-Id": st["escritorio"]["office_id"]}, timeout=30)
        assert r.status_code in (401, 403)


class TestDjenPublicacoesCampos:
    def test_campos_nova_hoje_e_sem_em(self, dono, pubs):
        r = requests.get(f"{API}/office/djen/publicacoes", headers=dono, timeout=30)
        assert r.status_code == 200, r.text
        lst = {x["id"]: x for x in r.json()["publicacoes"]}
        for pid in pubs.values():
            assert pid in lst, pid
            assert "em" not in lst[pid]
            assert "office_id" not in lst[pid] and "_id" not in lst[pid]
            assert lst[pid]["prazo_vence"] is None
        assert lst[pubs["nova"]]["nova_hoje"] is True
        assert lst[pubs["borda"]]["nova_hoje"] is True
        assert lst[pubs["velha"]]["nova_hoje"] is False

    def test_prazo_vence_apos_criar(self, dono, pubs):
        vence = (datetime.now(SP).date() + timedelta(days=12)).isoformat()
        r = requests.post(f"{API}/office/djen/prazo", headers=dono, json={"publicacao_id": pubs["nova"], "vence": vence}, timeout=30)
        assert r.status_code == 200, r.text
        g = requests.get(f"{API}/office/djen/publicacoes", headers=dono, timeout=30).json()
        x = next(i for i in g["publicacoes"] if i["id"] == pubs["nova"])
        assert x["prazo_criado"] is True
        assert x["prazo_vence"] == vence
        assert x["nova_hoje"] is True
        outra = next(i for i in g["publicacoes"] if i["id"] == pubs["velha"])
        assert outra["prazo_vence"] is None

    def test_prazo_vence_some_se_tarefa_apagada(self, st, dono, pubs):
        # tarefa marcada como apagada: prazo_vence volta a null (prazo_criado continua True)
        oid = st["escritorio"]["office_id"]
        vence = (datetime.now(SP).date() + timedelta(days=5)).isoformat()
        r = requests.post(f"{API}/office/djen/prazo", headers=dono, json={"publicacao_id": pubs["borda"], "vence": vence}, timeout=30)
        assert r.status_code == 200, r.text
        db.office_crm_tarefas.update_many({"office_id": oid, "publicacao_id": pubs["borda"]}, {"$set": {"apagada_em": datetime.now(timezone.utc)}})
        g = requests.get(f"{API}/office/djen/publicacoes", headers=dono, timeout=30).json()
        x = next(i for i in g["publicacoes"] if i["id"] == pubs["borda"])
        print("borda apagada ->", x["prazo_criado"], x["prazo_vence"])
        assert x["prazo_vence"] is None
