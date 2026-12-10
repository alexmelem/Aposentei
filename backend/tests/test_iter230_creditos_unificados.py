# iter230: Créditos Unificados — serviços pessoais pagos pela assinatura do espaço descontam do saldo do espaço
# (ilim_pf_usos.office_id + cobranca.creditos_usados_mes), sem contagem dupla; plano pessoal próprio não entra no espaço.
import os
import random
import sys
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
sys.path.insert(0, "/app/backend")
import cobranca as COB  # noqa: E402
import catalogo as K  # noqa: E402

ILIM_PF = "ilimitado-consumidor"
SEM_IA = COB.SEM_IA | {"conferencia-carta", "isencao-ir-doenca-grave", "restituicao-teto", "guia-contribuicao-atraso", "planejamento-empresario"}
PF_SLUGS = [i["slug"] for i in K.vitrine(COB.CATALOGO) if i.get("slug") not in SEM_IA and i.get("modelo") == "avulso" and i.get("preco_centavos")]


def _cpf():
    while True:
        n = [random.randint(0, 9) for _ in range(9)]
        for _ in range(2):
            s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
            n.append(0 if s % 11 < 2 else 11 - s % 11)
        d = "".join(map(str, n))
        if len(set(d)) > 1:
            return d


def _ses(token):
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    return s


def _novo(nome):
    r = requests.post(f"{BASE_URL}/api/auth/pin/criar-conta", json={"cpf": _cpf(), "nome": nome, "pin": "1357", "aceite": True}, timeout=20)
    assert r.status_code == 200, r.text
    return r.json()["user"]["user_id"], _ses(r.json()["session_token"])


def _sub(office_id):
    t = datetime.now(timezone.utc)
    DB.subscriptions.insert_one({"office_id": office_id, "status": "ativa", "ilimitado": True, "plano": "ilim_escritorio", "periodicidade": "mensal",
                                 "pago_ate": t + timedelta(days=30), "ciclo_inicio": t, "cancelada_em": None, "TEST": True})


def _limpar(uid, offs):
    DB.subscriptions.delete_many({"office_id": {"$in": offs}})
    DB.consumos.delete_many({"office_id": {"$in": offs}})
    DB.ilim_pf_usos.delete_many({"user_id": uid})
    DB.servico_pedidos.delete_many({"user_id": uid, "TEST": True})
    DB.office_members.delete_many({"office_id": {"$in": offs}})
    DB.offices.delete_many({"office_id": {"$in": offs}})
    DB.acesso_espaco_log.delete_many({"user_id": uid})
    DB.users.delete_one({"user_id": uid})


@pytest.fixture(scope="module")
def conta():
    uid, s = _novo("TEST_Unificado")
    a = s.post(f"{BASE_URL}/api/espacos", json={"catalogo": "escritorio", "nome": "TEST_Unif_A"}, timeout=20).json()["office_id"]
    b = s.post(f"{BASE_URL}/api/espacos", json={"catalogo": "contabil", "nome": "TEST_Unif_B_semAss"}, timeout=20).json()["office_id"]
    _sub(a)
    yield {"uid": uid, "s": s, "a": a, "b": b}
    _limpar(uid, [a, b])


@pytest.fixture(scope="module")
def conta_pf():
    uid, s = _novo("TEST_Unif_PlanoProprio")
    c = s.post(f"{BASE_URL}/api/espacos", json={"catalogo": "escritorio", "nome": "TEST_Unif_C"}, timeout=20).json()["office_id"]
    _sub(c)
    t = datetime.now(timezone.utc)
    DB.servico_pedidos.insert_one({"pedido_id": f"TEST_{uuid.uuid4().hex[:10]}", "user_id": uid, "slug": ILIM_PF, "status": "pago", "plano": "ilim_consumidor",
                                   "pago_ate": t + timedelta(days=30), "paid_at": t, "created_at": t, "TEST": True})
    yield {"uid": uid, "s": s, "c": c}
    _limpar(uid, [c])


def _office_uso(s, office_id):
    assert s.post(f"{BASE_URL}/api/espacos/ativo", json={"office_id": office_id}, timeout=20).status_code == 200
    r = s.get(f"{BASE_URL}/api/office/uso", timeout=20)
    assert r.status_code == 200, r.text
    return r.json()


def _pf_uso(s):
    r = s.get(f"{BASE_URL}/api/consumidor/ilimitado", timeout=20)
    assert r.status_code == 200, r.text
    return r.json()["uso"]


def _office_usar(s, n, usados_slugs, probe=False):
    """Consome n serviços com IA no espaço ativo; devolve (slugs consumidos, última resposta não consumida)."""
    svs = s.get(f"{BASE_URL}/api/espaco/servicos", timeout=20).json()["servicos"]
    feitos, ult = [], None
    for x in [x for x in svs if x["creditos"] == 1 and x.get("pode") and x["slug"] not in usados_slugs]:
        if len(feitos) >= n and not probe:
            return feitos, None
        r = s.post(f"{BASE_URL}/api/espaco/servico/{x['slug']}/usar", json={"key": f"TEST_{uuid.uuid4().hex[:8]}"}, timeout=30)
        if r.status_code == 200 and r.json()["consumo"]["status"] == "na_ferramenta":
            continue
        if len(feitos) >= n:
            return feitos, r
        assert r.status_code == 200, (x["slug"], r.status_code, r.text)
        assert r.json()["consumo"]["status"] == "ilimitado", r.json()
        feitos.append(x["slug"])
    return feitos, ult


class TestUnificado:
    def test_00_premissas(self):
        assert COB.LIMITE_MES["ilim_escritorio"] == 5
        assert len(PF_SLUGS) >= 4, PF_SLUGS

    def test_01_pf_consome_saldo_do_escritorio(self, conta):
        s = conta["s"]
        for sl in PF_SLUGS[:3]:
            r = s.post(f"{BASE_URL}/api/servicos/{sl}/usar-ilimitado", timeout=20)
            assert r.status_code == 200, (sl, r.text)
        j = r.json()
        assert j["plano"] == "ilim_escritorio" and j["limite"] == 5 and j["usados"] == 3 and j["restante"] == 2, j
        rows = list(DB.ilim_pf_usos.find({"user_id": conta["uid"]}, {"_id": 0}))
        assert len(rows) == 3 and all(x["office_id"] == conta["a"] and x["creditos"] == 1 for x in rows), rows

    def test_02_repetir_servico_liberado_nao_cobra(self, conta):
        r = conta["s"].post(f"{BASE_URL}/api/servicos/{PF_SLUGS[0]}/usar-ilimitado", timeout=20)
        assert r.status_code == 200 and r.json()["usados"] == 3, r.text
        assert DB.ilim_pf_usos.count_documents({"user_id": conta["uid"]}) == 3

    def test_03_escritorio_mostra_3(self, conta):
        u = _office_uso(conta["s"], conta["a"])
        assert u["plano"] == "ilim_escritorio" and u["limite"] == 5 and u["usados"] == 3, u
        r = conta["s"].get(f"{BASE_URL}/api/espaco/servico/{PF_SLUGS[0]}/pagina", timeout=20)
        if r.status_code == 200:
            assert r.json()["usos_mes"] == 3 and r.json()["limite_mes"] == 5, r.json()
        assert COB.LIMITE_MES and DB.ilim_pf_usos.count_documents({"office_id": conta["a"]}) == 3

    def test_04_espaco_sem_assinatura_ve_saldo_da_conta(self, conta):
        u = _office_uso(conta["s"], conta["b"])
        assert u["usados"] == 3 and u["limite"] == 5, u

    def test_05_escritorio_usa_so_2(self, conta):
        s = conta["s"]
        s.post(f"{BASE_URL}/api/espacos/ativo", json={"office_id": conta["a"]}, timeout=20)
        feitos, ult = _office_usar(s, 2, set(), probe=True)
        assert len(feitos) == 2, feitos
        assert ult is not None, "sem 3º serviço para testar o limite"
        assert ult.status_code == 402 and ult.json()["detail"] == "limite_uso_mes", (ult.status_code, ult.text)
        assert DB.consumos.count_documents({"office_id": conta["a"], "status": "ilimitado"}) == 2
        u = _office_uso(s, conta["a"])
        assert u["usados"] == 5, u
        pg = s.get(f"{BASE_URL}/api/espaco/servico/{feitos[0]}/pagina", timeout=20)
        assert pg.status_code == 200 and pg.json()["usos_mes"] == 5 and pg.json()["limite_mes"] == 5, pg.text

    def test_06_pessoal_zerado_sem_contagem_dupla(self, conta):
        u = _pf_uso(conta["s"])
        assert u["usados"] == 5 and u["restante"] == 0 and u["limite"] == 5, u
        r = conta["s"].post(f"{BASE_URL}/api/servicos/{PF_SLUGS[3]}/usar-ilimitado", timeout=20)
        assert r.status_code == 402 and r.json()["detail"] == "limite_uso_mes", r.text
        assert DB.ilim_pf_usos.count_documents({"user_id": conta["uid"]}) == 3


class TestPlanoProprio:
    def test_pf_proprio_nao_entra_no_escritorio(self, conta_pf):
        s = conta_pf["s"]
        r = s.post(f"{BASE_URL}/api/servicos/{PF_SLUGS[0]}/usar-ilimitado", timeout=20)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["plano"] == "ilim_consumidor" and j["usados"] == 1 and j["limite"] == COB.LIMITE_MES["ilim_consumidor"], j
        row = DB.ilim_pf_usos.find_one({"user_id": conta_pf["uid"]})
        assert row["office_id"] is None, row
        u = _office_uso(s, conta_pf["c"])
        assert u["usados"] == 0, u

    def test_office_uso_nao_entra_no_pf_proprio(self, conta_pf):
        s = conta_pf["s"]
        s.post(f"{BASE_URL}/api/espacos/ativo", json={"office_id": conta_pf["c"]}, timeout=20)
        feitos, _ = _office_usar(s, 1, set())
        assert len(feitos) == 1
        assert _office_uso(s, conta_pf["c"])["usados"] == 1
        assert _pf_uso(s)["usados"] == 1


@pytest.fixture(scope="module")
def conta_rev():
    uid, s = _novo("TEST_Unif_Reverso")
    a = s.post(f"{BASE_URL}/api/espacos", json={"catalogo": "escritorio", "nome": "TEST_Unif_R"}, timeout=20).json()["office_id"]
    _sub(a)
    yield {"uid": uid, "s": s, "a": a}
    _limpar(uid, [a])


class TestReverso:
    def test_escritorio_4_pessoal_so_1(self, conta_rev):
        s = conta_rev["s"]
        s.post(f"{BASE_URL}/api/espacos/ativo", json={"office_id": conta_rev["a"]}, timeout=20)
        feitos, _ = _office_usar(s, 4, set())
        assert len(feitos) == 4, feitos
        u = _pf_uso(s)
        assert u["usados"] == 4 and u["restante"] == 1, u
        assert s.post(f"{BASE_URL}/api/servicos/{PF_SLUGS[0]}/usar-ilimitado", timeout=20).status_code == 200
        r = s.post(f"{BASE_URL}/api/servicos/{PF_SLUGS[1]}/usar-ilimitado", timeout=20)
        assert r.status_code == 402 and r.json()["detail"] == "limite_uso_mes", r.text
        assert _office_uso(s, conta_rev["a"])["usados"] == 5
