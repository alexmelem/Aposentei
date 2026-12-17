# Iter345: DJEN vínculo publicação -> cliente/caso pelo número do processo (GET /office/djen/publicacoes) e prazo com client_id/case_id (POST /office/djen/prazo).
# Requer: python /app/backend/tests/ui_setup_iter341_djen.py setup (gera /tmp/iter341.json)
import json
import os
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SP = timezone(timedelta(hours=-3))
U = uuid.uuid4().hex[:5]
# números distintos por cenário (dígitos únicos por execução)
N_CASO = f"00{U[:3]}11-22.2026.8.26.0100".replace("a", "1").replace("b", "2").replace("c", "3").replace("d", "4").replace("e", "5").replace("f", "6")
DIG = "".join(ch for ch in N_CASO if ch.isdigit())
N_CLI = f"77{DIG[2:7]}-33.2026.8.26.0200"
N_SEM = f"55{DIG[2:7]}-44.2026.8.26.0300"
N_OUTRO = f"66{DIG[2:7]}-55.2026.8.26.0400"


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
    assert r.status_code in (200, 409), r.text
    return h


@pytest.fixture(scope="module")
def seed(st, dono):
    oid = st["escritorio"]["office_id"]
    outro = st["contabil"]["office_id"]
    now = datetime.now(timezone.utc)
    hoje = datetime.now(SP).date().isoformat()
    cA, cB, cX = f"oc_TEST_a{U}", f"oc_TEST_b{U}", f"oc_TEST_x{U}"
    caso = f"case_TEST_{U}"
    # cliente A tem caso com N_CASO (sem pontos no caso); cliente B tem N_CASO no cadastro (caso deve vencer) e N_CLI só no cadastro
    db.office_clients.insert_many([
        {"office_id": oid, "client_id": cA, "name": "TEST_Cliente Caso", "processo": "", "created_at": now},
        {"office_id": oid, "client_id": cB, "name": "TEST_Cliente Cadastro", "processo": N_CASO, "created_at": now},
        {"office_id": oid, "client_id": f"oc_TEST_c{U}", "name": "TEST_Cliente Cadastro2", "processo": N_CLI, "created_at": now},
        {"office_id": outro, "client_id": cX, "name": "TEST_Cliente Outro Escritorio", "processo": N_OUTRO, "created_at": now},
    ])
    db.office_cases.insert_one({"office_id": oid, "case_id": caso, "client_id": cA, "processo": DIG, "title": "TEST_Caso Aposentadoria", "created_at": now})
    base = {"office_id": oid, "tribunal": "TJSP", "orgao": "1ª Vara", "tipo": "Intimação", "texto": "TEST_ texto", "oab": "123456", "uf": "SP",
            "link": "", "hash": "", "prazo_criado": False, "disponibilizacao": hoje, "em": now}
    ids = {k: f"TEST_i345{k}{U}" for k in ("caso", "cli", "sem", "outro")}
    db.djen_publicacoes.insert_many([
        {**base, "id": ids["caso"], "processo": N_CASO},
        {**base, "id": ids["cli"], "processo": N_CLI},
        {**base, "id": ids["sem"], "processo": N_SEM},
        {**base, "id": ids["outro"], "processo": N_OUTRO},
    ])
    yield {"ids": ids, "cA": cA, "cB": cB, "cC": f"oc_TEST_c{U}", "caso": caso, "oid": oid}
    for pid in ids.values():
        db.djen_publicacoes.delete_one({"office_id": oid, "id": pid})
        db.office_crm_tarefas.delete_many({"office_id": oid, "publicacao_id": pid})
    for cid in (cA, cB, f"oc_TEST_c{U}"):
        db.office_clients.delete_one({"office_id": oid, "client_id": cid})
    db.office_clients.delete_one({"office_id": outro, "client_id": cX})
    db.office_cases.delete_one({"office_id": oid, "case_id": caso})


def _pubs(h):
    r = requests.get(f"{API}/office/djen/publicacoes", headers=h, timeout=30)
    assert r.status_code == 200, r.text
    return {p["id"]: p for p in r.json()["publicacoes"]}


class TestDjenVinculo:
    def test_caso_tem_prioridade_e_ignora_pontuacao(self, dono, seed):
        v = _pubs(dono)[seed["ids"]["caso"]]["vinculo"]
        assert v == {"client_id": seed["cA"], "cliente": "TEST_Cliente Caso", "case_id": seed["caso"], "caso": "TEST_Caso Aposentadoria"}, v

    def test_cadastro_do_cliente(self, dono, seed):
        v = _pubs(dono)[seed["ids"]["cli"]]["vinculo"]
        assert v == {"client_id": seed["cC"], "cliente": "TEST_Cliente Cadastro2", "case_id": None, "caso": None}, v

    def test_sem_vinculo_null(self, dono, seed):
        p = _pubs(dono)[seed["ids"]["sem"]]
        assert "vinculo" in p and p["vinculo"] is None

    def test_nunca_outro_escritorio(self, dono, seed):
        assert _pubs(dono)[seed["ids"]["outro"]]["vinculo"] is None

    def test_advogado_convidado_ve_vinculo(self, st, seed):
        h = H(st["advogado"]["token"], st["escritorio"]["office_id"])
        r = requests.get(f"{API}/office/djen/publicacoes", headers=h, timeout=30)
        assert r.status_code == 200, r.text
        p = {x["id"]: x for x in r.json()["publicacoes"]}
        assert p[seed["ids"]["caso"]]["vinculo"]["case_id"] == seed["caso"]


class TestDjenPrazoVinculo:
    def test_prazo_com_caso(self, dono, seed):
        venc = (date.today() + timedelta(days=20)).isoformat()
        r = requests.post(f"{API}/office/djen/prazo", headers=dono, json={"publicacao_id": seed["ids"]["caso"], "vence": venc}, timeout=30)
        assert r.status_code == 200, r.text
        t = db.office_crm_tarefas.find_one({"office_id": seed["oid"], "tarefa_id": r.json()["tarefa_id"]}, {"_id": 0})
        assert t["client_id"] == seed["cA"] and t["case_id"] == seed["caso"]
        assert t["titulo"] == f"Prazo DJEN — TEST_Cliente Caso · {N_CASO}", t["titulo"]
        # pub agora mostra prazo_vence e mantém vínculo
        p = _pubs(dono)[seed["ids"]["caso"]]
        assert p["prazo_criado"] is True and p["prazo_vence"] == venc and p["vinculo"]["case_id"] == seed["caso"]

    def test_prazo_so_cliente(self, dono, seed):
        venc = (date.today() + timedelta(days=21)).isoformat()
        r = requests.post(f"{API}/office/djen/prazo", headers=dono, json={"publicacao_id": seed["ids"]["cli"], "vence": venc}, timeout=30)
        assert r.status_code == 200, r.text
        t = db.office_crm_tarefas.find_one({"office_id": seed["oid"], "tarefa_id": r.json()["tarefa_id"]}, {"_id": 0})
        assert t["client_id"] == seed["cC"] and t["case_id"] is None
        assert t["titulo"] == f"Prazo DJEN — TEST_Cliente Cadastro2 · {N_CLI}"

    def test_prazo_sem_vinculo(self, dono, seed):
        venc = (date.today() + timedelta(days=22)).isoformat()
        r = requests.post(f"{API}/office/djen/prazo", headers=dono, json={"publicacao_id": seed["ids"]["sem"], "vence": venc}, timeout=30)
        assert r.status_code == 200, r.text
        t = db.office_crm_tarefas.find_one({"office_id": seed["oid"], "tarefa_id": r.json()["tarefa_id"]}, {"_id": 0})
        assert t["client_id"] is None and t["case_id"] is None
        assert t["titulo"] == f"Prazo DJEN — {N_SEM}"

    def test_prazo_repetido_nao_duplica(self, dono, seed):
        r = requests.post(f"{API}/office/djen/prazo", headers=dono, json={"publicacao_id": seed["ids"]["caso"], "vence": date.today().isoformat()}, timeout=30)
        assert r.status_code == 200 and r.json().get("ja_existia") is True
        assert db.office_crm_tarefas.count_documents({"office_id": seed["oid"], "publicacao_id": seed["ids"]["caso"]}) == 1


class TestDjenColetar:
    def test_coletar_424_neutro(self, dono, seed):
        r = requests.post(f"{API}/office/djen/coletar", headers=dono, timeout=90)
        assert r.status_code in (200, 424), r.text
        if r.status_code == 424:
            assert r.json()["detail"]["codigo"] == "DJEN-02"
