# iter379: GET /api/office/uso — contador geral de créditos (pacote, pacote_usados, por_servico, custos)
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cobranca as _cob  # noqa: E402

DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
EMAIL, SENHA = "test_owner_desat@exemplo.com", "Teste123!"


@pytest.fixture(scope="module")
def ctx():
    r = requests.post(f"{API}/auth/login", json={"email": EMAIL, "password": SENHA})
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code}")
    tok = r.json()["session_token"]
    u = DB.users.find_one({"email": EMAIL}, {"_id": 0, "user_id": 1})
    off = DB.offices.find_one({"owner_user_id": u["user_id"]}, {"_id": 0, "office_id": 1, "kind": 1})
    return {"h": {"Authorization": f"Bearer {tok}", "X-Office-Id": off["office_id"]}, "oid": off["office_id"], "kind": off.get("kind")}


def uso(ctx):
    r = requests.get(f"{API}/office/uso", headers=ctx["h"])
    assert r.status_code == 200, r.text
    return r.json()


# --- contrato base
class TestUsoContrato:
    def test_sem_auth_401(self):
        assert requests.get(f"{API}/office/uso").status_code == 401

    def test_campos_novos(self, ctx):
        d = uso(ctx)
        for k in ("limite", "usados", "extras", "pacote", "pacote_usados", "por_servico", "custos"):
            assert k in d, k
        assert isinstance(d["pacote"], int) and isinstance(d["pacote_usados"], int)
        assert isinstance(d["por_servico"], list) and isinstance(d["custos"], list)
        assert "_id" not in str(d)

    def test_pacote_7_sem_plano(self, ctx):
        d = uso(ctx)
        assert d["plano"] is None and d["limite"] == 0
        assert d["pacote"] == 7, d["pacote"]

    def test_custos_tabela(self, ctx):
        c = uso(ctx)["custos"]
        assert len(c) >= 8
        assert all(isinstance(x["servico"], str) and isinstance(x["creditos"], str) and x["servico"] and x["creditos"] for x in c)
        assert any("Leitura de documento" in x["servico"] for x in c)
        assert any(x["creditos"] == "sem crédito" for x in c)


# --- por_servico e pacote_usados com dados TEST_ plantados (limpos pelo _id)
@pytest.fixture
def plantado(ctx):
    oid = ctx["oid"]
    slug = (_cob.CATALOGO["empresa"] if ctx["kind"] == "empresa" else _cob.CATALOGO["escritorio"])[0]
    agora = datetime.now(timezone.utc)
    tag = uuid.uuid4().hex[:8]
    docs = [
        {"office_id": oid, "key": f"TEST_{tag}_a", "servico": slug["slug"], "creditos": 0, "status": "ilimitado", "custo_normal": 3, "at": agora},
        {"office_id": oid, "key": f"TEST_{tag}_b", "servico": slug["slug"], "creditos": 0, "status": "ilimitado", "custo_normal": 3, "at": agora},
        {"office_id": oid, "key": f"TEST_{tag}_c", "servico": "leitura:cnis", "creditos": 0, "status": "ilimitado", "custo_normal": 1, "at": agora},
        {"office_id": oid, "key": f"TEST_{tag}_d", "servico": "leitura:ppp", "creditos": 0, "status": "ilimitado", "custo_normal": 1, "at": agora},
    ]
    ids = DB.consumos.insert_many([dict(d) for d in docs]).inserted_ids
    ux = DB.credit_usos_extra.insert_one({"office_id": oid, "grant_id": f"TEST_{tag}", "motivo": "TEST_", "em": agora}).inserted_id
    yield {"nome": slug["nome"], "tag": tag}
    DB.consumos.delete_many({"_id": {"$in": ids}})
    DB.credit_usos_extra.delete_one({"_id": ux})


class TestPorServico:
    def test_agrupamento_e_soma(self, ctx, plantado):
        d = uso(ctx)
        por = {x["servico"]: x for x in d["por_servico"]}
        assert por[plantado["nome"]]["vezes"] == 2 and por[plantado["nome"]]["creditos"] == 6
        le = por["Leitura de documento por IA"]
        assert le["vezes"] == 2 and le["creditos"] == 2
        cr = [x["creditos"] for x in d["por_servico"]]
        assert cr == sorted(cr, reverse=True)
        assert len(d["por_servico"]) <= 8

    def test_pacote_usados_conta_mes(self, ctx, plantado):
        assert uso(ctx)["pacote_usados"] >= 1

    def test_usados_bate_com_por_servico(self, ctx, plantado):
        d = uso(ctx)
        assert d["usados"] >= 8  # 3+3+1+1 plantados com status ilimitado


# --- consistência do contador: consumo 'debitado' (sem plano, gasta o pacote) e 'ilimitado_extra'
class TestConsistencia:
    def test_debitado_entra_no_contador(self, ctx):
        """Escritório sem plano: consumir() debita credit_grants (inclui pacote) com status 'debitado' e não grava credit_usos_extra."""
        oid = ctx["oid"]
        antes = uso(ctx)
        _id = DB.consumos.insert_one({"office_id": oid, "key": f"TEST_{uuid.uuid4().hex[:8]}", "servico": "TEST_svc", "creditos": 2,
                                      "status": "debitado", "at": datetime.now(timezone.utc)}).inserted_id
        try:
            d = uso(ctx)
            visto = (d["usados"] + d["pacote_usados"]) - (antes["usados"] + antes["pacote_usados"])
            noporserv = any(x["servico"].lower().startswith("test") for x in d["por_servico"])
            assert visto == 2 or noporserv, "consumo 'debitado' (crédito/pacote gasto sem plano) não aparece em usados nem em por_servico"
        finally:
            DB.consumos.delete_one({"_id": _id})

    def test_ilimitado_extra_entra_em_usados(self, ctx):
        """Plano com usos_extras: consumo 'ilimitado_extra' decrementa extras; precisa contar em usados senão o total encolhe."""
        oid = ctx["oid"]
        antes = uso(ctx)["usados"]
        _id = DB.consumos.insert_one({"office_id": oid, "key": f"TEST_{uuid.uuid4().hex[:8]}", "servico": "TEST_svc2", "creditos": 0,
                                      "status": "ilimitado_extra", "custo_normal": 2, "at": datetime.now(timezone.utc)}).inserted_id
        try:
            assert uso(ctx)["usados"] - antes == 2, "ilimitado_extra aparece em por_servico mas não em usados"
        finally:
            DB.consumos.delete_one({"_id": _id})
