# Motor pesado da Empresa (iter: métrica usos por crédito): /api/espaco/motor-uso + cobrança nas rotas pesadas da folha
import os
import uuid
import asyncio
import pytest
import requests
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
OID = "of_demo_empresa"
FUNCOES = ["rpa", "folha-fechar", "folha-importar", "folha-esocial", "ponto-lancar", "plr"]


def _db():
    return AsyncIOMotorClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]


def run(coro_fn):
    async def w():
        db = _db()
        try:
            return await coro_fn(db)
        finally:
            db.client.close()
    return asyncio.run(w())


def _login(office):
    r = requests.post(f"{BASE_URL}/api/auth/senha/entrar", json={"cpf": "52998224725", "senha": "Revisao2026"})
    if r.status_code != 200:
        pytest.skip(f"login demo falhou {r.status_code}")
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {r.json()['session_token']}", "X-Office-Id": office})
    a = s.post(f"{BASE_URL}/api/espacos/ativo", json={"office_id": office})
    assert a.status_code == 200, a.text
    return s


@pytest.fixture(scope="module")
def ses():
    return _login(OID)


@pytest.fixture(scope="module")
def empresa(ses):
    r = ses.post(f"{BASE_URL}/api/folha/empresas", json={"razao": f"TEST_Motor {uuid.uuid4().hex[:6]}", "regime": "geral"})
    assert r.status_code == 200, r.text
    eid = r.json()["empresa_id"]
    from datetime import datetime, timezone
    created = {"eid": eid, "consumo_ids": [], "t0": datetime.now(timezone.utc)}
    yield created
    eids = [eid] + created.get("extra_eids", [])
    async def clean(db):
        await db.consumos.delete_many({"_id": {"$in": created["consumo_ids"]}})
        await db.motor_custos.delete_many({"office_id": OID, "at": {"$gte": created["t0"]}})  # amostras de custo geradas pelo teste
        for e in eids:
            await db.folha_empresas.delete_one({"empresa_id": e, "office_id": OID})
            await db.folha_competencias.delete_many({"empresa_id": e, "office_id": OID})
            await db.folha_funcionarios.delete_many({"empresa_id": e, "office_id": OID})
    run(clean)


def _rpa_body(valor=1500.0):
    return {"nome": "TEST_Autonomo", "cpf": "52998224725", "servico": "TEST servico", "valor": valor, "data": "2026-12-10"}


def _motor_docs(funcao):
    async def q(db):
        return await db.consumos.find({"office_id": OID, "key": {"$regex": f"^motor:{funcao}:"}}).to_list(1000)
    return run(q)


class TestMotorUso:
    @pytest.mark.parametrize("funcao", FUNCOES)
    def test_motor_uso_empresa_ativa(self, ses, funcao):
        r = ses.get(f"{BASE_URL}/api/espaco/motor-uso", params={"funcao": funcao})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["assinatura"] is True, d
        assert isinstance(d["por_credito"], int) and d["por_credito"] >= 1
        for k in ("feitas_mes", "restam_no_credito", "creditos_restantes", "pacotes"):
            assert k in d
        assert isinstance(d["pacotes"], list) and len(d["pacotes"]) > 0
        assert isinstance(d["creditos_restantes"], int)

    def test_motor_uso_invalid_funcao(self, ses):
        r = ses.get(f"{BASE_URL}/api/espaco/motor-uso", params={"funcao": "X;drop"})
        assert r.status_code == 422


class TestRpaCobranca:
    def test_rpa_idempotent_and_metric(self, ses, empresa):
        before_ids = {d["_id"] for d in _motor_docs("rpa")}
        async def mc(db):
            return await db.motor_custos.count_documents({"funcao": "rpa"})
        mc0 = run(mc)
        body = _rpa_body(1234.56 + (uuid.uuid4().int % 1000) / 100)
        r = ses.post(f"{BASE_URL}/api/folha/empresas/{empresa['eid']}/rpa/calcular", json=body)
        assert r.status_code == 200, r.text
        new = [d for d in _motor_docs("rpa") if d["_id"] not in before_ids]
        empresa["consumo_ids"] += [d["_id"] for d in new]
        assert len(new) == 1
        assert new[0]["key"].startswith("motor:rpa:")
        first_cost = new[0]["custo_normal"]
        print("first rpa custo_normal", first_cost, "feitas_antes", len(before_ids))
        if len(before_ids) == 0:
            assert first_cost == 1
        assert run(mc) == mc0 + 1
        # mesmo corpo: não grava outro
        r = ses.post(f"{BASE_URL}/api/folha/empresas/{empresa['eid']}/rpa/calcular", json=body)
        assert r.status_code == 200
        new2 = [d for d in _motor_docs("rpa") if d["_id"] not in before_ids]
        assert len(new2) == 1
        # corpo diferente: grava com custo 0
        body2 = {**body, "valor": body["valor"] + 1}
        r = ses.post(f"{BASE_URL}/api/folha/empresas/{empresa['eid']}/rpa/calcular", json=body2)
        assert r.status_code == 200
        new3 = [d for d in _motor_docs("rpa") if d["_id"] not in before_ids]
        empresa["consumo_ids"] += [d["_id"] for d in new3 if d["_id"] not in empresa["consumo_ids"]]
        assert len(new3) == 2
        u = ses.get(f"{BASE_URL}/api/espaco/motor-uso", params={"funcao": "rpa"}).json()
        if u["por_credito"] > 2 and len(before_ids) == 0:
            assert sorted(d["custo_normal"] for d in new3) == [0, 1]
            assert u["feitas_mes"] == 2 and u["restam_no_credito"] == u["por_credito"] - 2


class TestFecharOrdem:
    def test_fechar_409_no_charge_then_200_charges(self, ses, empresa):
        eid = empresa["eid"]
        comp = "2026-11"
        before = {d["_id"] for d in _motor_docs("folha-fechar")}
        # guias_pagas sem fechar -> 409; e reabrir fechada pós-fechamento
        ses.get(f"{BASE_URL}/api/folha/empresas/{eid}/competencias/{comp}")
        r = ses.post(f"{BASE_URL}/api/folha/empresas/{eid}/competencias/{comp}/status", params={"status": "guias_pagas"})
        assert r.status_code == 409
        r = ses.post(f"{BASE_URL}/api/folha/empresas/{eid}/competencias/{comp}/status", params={"status": "fechada"})
        assert r.status_code == 200, r.text
        new = [d for d in _motor_docs("folha-fechar") if d["_id"] not in before]
        empresa["consumo_ids"] += [d["_id"] for d in new]
        assert len(new) == 1
        # fechar de novo já fechada -> 409, não deve gravar
        r = ses.post(f"{BASE_URL}/api/folha/empresas/{eid}/competencias/{comp}/status", params={"status": "fechada"})
        assert r.status_code == 409
        new2 = [d for d in _motor_docs("folha-fechar") if d["_id"] not in before]
        assert len(new2) == 1
        # reabrir e fechar de novo: mesma chave, não conta outro uso
        assert ses.post(f"{BASE_URL}/api/folha/empresas/{eid}/competencias/{comp}/status", params={"status": "aberta"}).status_code == 200
        assert ses.post(f"{BASE_URL}/api/folha/empresas/{eid}/competencias/{comp}/status", params={"status": "fechada"}).status_code == 200
        assert len([d for d in _motor_docs("folha-fechar") if d["_id"] not in before]) == 1


class TestFalhaNaoCobra:
    """Pedidos que falham na validação não deveriam gastar uso."""

    def test_ponto_lancar_comp_fechada_charges(self, ses, empresa):
        eid = empresa["eid"]
        comp = "2026-11"  # fechada no teste anterior
        before = {d["_id"] for d in _motor_docs("ponto-lancar")}
        r = ses.post(f"{BASE_URL}/api/folha/empresas/{eid}/ponto/{comp}/lancar")
        new = [d for d in _motor_docs("ponto-lancar") if d["_id"] not in before]
        empresa["consumo_ids"] += [d["_id"] for d in new]
        print("ponto-lancar comp fechada:", r.status_code, r.text[:200], "novos consumos:", len(new))
        assert r.status_code != 200
        assert len(new) == 0, f"ponto-lancar gravou consumo mesmo com erro {r.status_code}"

    def test_plr_sem_funcionarios_charges(self, ses, empresa):
        eid = empresa["eid"]
        before = {d["_id"] for d in _motor_docs("plr")}
        r = ses.post(f"{BASE_URL}/api/folha/empresas/{eid}/plr", json={"modo": "igual", "valor": 1000, "data_pagamento": "2026-12-15"})
        new = [d for d in _motor_docs("plr") if d["_id"] not in before]
        empresa["consumo_ids"] += [d["_id"] for d in new]
        print("plr sem funcs:", r.status_code, r.text[:200], "novos consumos:", len(new))
        assert r.status_code != 200
        assert len(new) == 0, f"PLR gravou consumo mesmo com erro {r.status_code}"


    def test_importar_comp_fechada_charges(self, ses, empresa):
        eid = empresa["eid"]
        before = {d["_id"] for d in _motor_docs("folha-importar")}
        files = {"file": ("TEST_x.csv", b"nome;cpf;salario\nTEST;52998224725;2000\n", "text/csv")}
        r = ses.post(f"{BASE_URL}/api/folha/empresas/{eid}/importar", data={"competencia": "2026-11"}, files=files)
        new = [d for d in _motor_docs("folha-importar") if d["_id"] not in before]
        empresa["consumo_ids"] += [d["_id"] for d in new]
        print("importar comp fechada:", r.status_code, r.text[:120], "novos consumos:", len(new))
        assert r.status_code == 409
        assert len(new) == 0, f"importar gravou consumo mesmo com erro {r.status_code}"


class TestLimite402:
    def test_mo10_when_exhausted(self, ses, empresa):
        u = ses.get(f"{BASE_URL}/api/espaco/motor-uso", params={"funcao": "folha-esocial"}).json()
        if u["avulsos"]:
            pytest.skip("escritório tem pacote/extra: não consumir")
        if u["feitas_mes"] % u["por_credito"] != 0:
            pytest.skip("próximo uso não abre crédito")
        falta = u["creditos_restantes"]
        fill_id = None
        async def ins(db):
            from datetime import datetime, timezone
            r = await db.consumos.insert_one({"office_id": OID, "key": f"TEST_fill:{uuid.uuid4().hex}", "servico": "TEST_fill", "creditos": 0,
                                              "status": "ilimitado", "custo_normal": falta, "at": datetime.now(timezone.utc)})
            return r.inserted_id
        fill_id = run(ins)
        try:
            u2 = ses.get(f"{BASE_URL}/api/espaco/motor-uso", params={"funcao": "folha-esocial"}).json()
            assert u2["creditos_restantes"] == 0
            before = {d["_id"] for d in _motor_docs("folha-esocial")}
            files = {"file": ("TEST_esocial.csv", b"52998224725;100,00\n", "text/csv")}
            r = ses.post(f"{BASE_URL}/api/folha/empresas/{empresa['eid']}/competencias/2026-12/esocial", files=files)
            new = [d for d in _motor_docs("folha-esocial") if d["_id"] not in before]
            empresa["consumo_ids"] += [d["_id"] for d in new]
            assert r.status_code == 402, r.text
            assert r.json()["detail"]["codigo"] == "MO-10"
            assert len(new) == 0
        finally:
            async def rm(db):
                await db.consumos.delete_one({"_id": fill_id})
            run(rm)


class TestZNaoEmpresa:
    # o espaço ativo do usuário demo é gravado no usuário (token sem sid): volta para a Empresa no fim
    def test_motor_uso_non_empresa(self):
        s = _login("of_demo_contabil")
        try:
            r = s.get(f"{BASE_URL}/api/espaco/motor-uso", params={"funcao": "rpa"})
            assert r.status_code == 200
            assert r.json()["assinatura"] is False
        finally:
            s.post(f"{BASE_URL}/api/espacos/ativo", json={"office_id": OID})
