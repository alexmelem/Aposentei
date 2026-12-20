# Iter411: feriados automáticos no espelho (nacionais, facultativos, locais), endpoint de feriados, lançar he100/banco
# e aviso de ponto esquecido (_ponto_lembretes com relógio e _notify simulados). Rodar com -n 0 (divide o mês com iter410).
import asyncio
import json
import os
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
sys.path.insert(0, "/app/backend")
import ponto as _pt  # noqa: E402

API = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
EID, FID = "TEST_ponto_emp", "TEST_ponto_f1"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
S = json.load(open("/tmp/iter336.json"))
OID = S["owner"]["office_id"]
OWNER = {"Authorization": f"Bearer {S['owner']['token']}"}
TZ = ZoneInfo("America/Sao_Paulo")
P = "2026-11"  # 02/11 seg Finados, 15/11 dom, 20/11 sex Consciência Negra, 10/11 ter feriado local TEST
LOCAIS = [{"data": "25/01", "nome": "TEST_Aniversario cidade"}, {"data": "2026-11-10", "nome": "TEST_Local unico"}]
START = datetime.now(timezone.utc)


def _put(**kw):
    body = {"lat": None, "lng": None, "raio_m": 200, "endereco": None, "tolerancia_min": 10, "banco_horas": False, "facultativos": True,
            "feriados_locais": LOCAIS, "lembretes": True, **kw}
    return requests.put(f"{API}/folha/empresas/{EID}/ponto/local", headers=OWNER, json=body)


def _bat(dia, h):
    DB.ponto_batidas.insert_one({"office_id": OID, "empresa_id": EID, "func_id": FID, "batida_id": f"pb_TEST{uuid.uuid4().hex[:8]}", "data": dia, "hora": h,
                                 "em": datetime.fromisoformat(f"{dia}T{h}:00").replace(tzinfo=TZ), "nsr": 990000, "tipo": "x"})


@pytest.fixture(scope="module", autouse=True)
def seed():
    assert _put().status_code == 200
    DB.ponto_batidas.delete_many({"func_id": FID, "data": {"$regex": f"^{P}-"}})
    _bat("2026-11-20", "08:00")
    _bat("2026-11-20", "12:00")
    yield
    DB.ponto_batidas.delete_many({"func_id": FID, "data": {"$regex": f"^{P}-"}})
    DB.ponto_dias.delete_many({"func_id": FID})
    DB.ponto_banco.delete_many({"func_id": FID})
    DB.cobranca_avisos.delete_many({"key": {"$regex": "^ponto:TEST_ponto_f1:"}})
    _put(facultativos=False, feriados_locais=[])


class TestFeriadosNacionais:
    def test_2026(self):
        f = _pt.feriados_nacionais(2026)
        assert len(f) == 10 and f["2026-04-03"] == "Sexta-feira Santa" and _pt.pascoa(2026) == date(2026, 4, 5)
        for k in ("01-01", "04-21", "05-01", "09-07", "10-12", "11-02", "11-15", "11-20", "12-25"):
            assert f"2026-{k}" in f
        fc = _pt.feriados_nacionais(2026, True)
        assert len(fc) == 13 and "2026-02-16" in fc and "2026-02-17" in fc and fc["2026-06-04"] == "Corpus Christi"

    def test_2027(self):
        assert _pt.pascoa(2027) == date(2027, 3, 28)
        fc = _pt.feriados_nacionais(2027, True)
        assert fc["2027-03-26"] == "Sexta-feira Santa" and "2027-02-08" in fc and "2027-02-09" in fc and "2027-05-27" in fc


class TestConfigFeriados:
    def test_get_feriados_local_flag(self):
        r = requests.get(f"{API}/folha/empresas/{EID}/ponto/feriados?ano=2026", headers=OWNER)
        assert r.status_code == 200, r.text
        d = {x["data"]: x for x in r.json()["feriados"]}
        assert d["2026-01-25"]["local"] is True and d["2026-11-10"]["local"] is True
        assert d["2026-12-25"]["local"] is False and d["2026-02-16"]["local"] is False  # facultativo não é local
        assert len(d) == 15

    def test_local_unico_so_no_ano(self):
        d = {x["data"] for x in requests.get(f"{API}/folha/empresas/{EID}/ponto/feriados?ano=2027", headers=OWNER).json()["feriados"]}
        assert "2027-01-25" in d and "2027-11-10" not in d

    def test_put_preserva_e_devolve(self):
        g = requests.get(f"{API}/folha/empresas/{EID}/ponto?mes={P}", headers=OWNER).json()["local"]
        assert g["facultativos"] is True and g["lembretes"] is True and len(g["feriados_locais"]) == 2

    @pytest.mark.parametrize("data", ["32/01", "00/05", "1/05", "25-01"])
    def test_data_invalida_422(self, data):
        assert _put(feriados_locais=[{"data": data, "nome": "TEST_x"}]).status_code == 422

    def test_iso_impossivel_422(self):
        r = _put(feriados_locais=[{"data": "2026-13-45", "nome": "TEST_x"}])
        _put()
        assert r.status_code == 422, f"aceitou data ISO inexistente: {r.status_code}"

    def test_limite_40(self):
        r = _put(feriados_locais=[{"data": f"{(i % 28) + 1:02d}/{(i // 28) + 1:02d}", "nome": "TEST_x"} for i in range(41)])
        assert r.status_code == 422
        assert _put().status_code == 200

    def test_sem_token_401(self):
        assert requests.get(f"{API}/folha/empresas/{EID}/ponto/feriados?ano=2026").status_code in (401, 403)


class TestEspelhoFeriado:
    def _dias(self):
        r = requests.get(f"{API}/folha/empresas/{EID}/ponto/{FID}?mes={P}", headers=OWNER)
        assert r.status_code == 200, r.text
        return r.json()["espelho"]

    def test_feriado_sem_batida(self):
        e = self._dias()
        d = {x["data"]: x for x in e["dias"]}
        assert d["2026-11-02"]["situacao"] == "feriado: Finados" and d["2026-11-02"]["previsto"] == 0
        assert d["2026-11-10"]["situacao"] == "feriado: TEST_Local unico"
        assert d["2026-11-03"]["situacao"] == "falta"  # dia útil normal continua falta
        assert {"2026-11-02", "2026-11-10", "2026-11-15", "2026-11-20"} <= set(e["feriados"])
        assert e["totais"]["feriados"] == 4

    def test_feriado_trabalhado(self):
        d = {x["data"]: x for x in self._dias()["dias"]}["2026-11-20"]
        assert d["situacao"] == "feriado trabalhado: Consciência Negra" and d["extra100"] == 240 and d["extra50"] == 0 and d["previsto"] == 0

    def test_lancar_he100(self):
        assert _put().status_code == 200
        r = requests.post(f"{API}/folha/empresas/{EID}/ponto/{P}/lancar", headers=OWNER)
        assert r.status_code == 200, r.text
        lanc = DB.folha_competencias.find_one({"office_id": OID, "empresa_id": EID, "competencia": P})["lancamentos"][FID]
        assert lanc["he100"] == 4.0

    def test_lancar_banco(self):
        assert _put(banco_horas=True).status_code == 200
        r = requests.post(f"{API}/folha/empresas/{EID}/ponto/{P}/lancar", headers=OWNER)
        assert r.status_code == 200, r.text
        m = DB.ponto_banco.find_one({"func_id": FID, "comp": P, "tipo": "mes"})
        lanc = DB.folha_competencias.find_one({"office_id": OID, "empresa_id": EID, "competencia": P})["lancamentos"][FID]
        _put()
        assert m["credito_min"] == 240 and lanc["he100"] == 0

    def test_portal_funcionario_ve_feriado(self):
        r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"})
        if r.status_code != 200:
            pytest.skip("login funcionário falhou")
        g = requests.get(f"{API}/portal-funcionario/{FID}/ponto?mes={P}", headers={"Authorization": f"Bearer {r.json()['session_token']}"})
        assert g.status_code == 200
        d = {x["data"]: x for x in g.json()["espelho"]["dias"]}
        assert d["2026-11-02"]["situacao"] == "feriado: Finados"


# ---- lembretes: um único loop asyncio (motor) com relógio falso, empresas limitadas à TEST e _notify capturado
async def _cenarios():
    import server
    real_db, real_dt, real_notify = server.db, server.datetime, server._notify
    sent = []

    class Coll:
        def __init__(self, c):
            self.c = c

        def __getattr__(self, n):
            return getattr(self.c, n)

        async def distinct(self, *a, **k):
            return [x for x in await self.c.distinct(*a, **k) if x == EID]

    class DBP:
        def __getattr__(self, n):
            c = getattr(real_db, n)
            return Coll(c) if n == "ponto_batidas" else c

    async def fake_notify(uid, titulo, *a, **k):
        sent.append(titulo)

    async def run(iso_dt):
        class FDT(real_dt):
            @classmethod
            def now(cls, tz=None):
                return real_dt.fromisoformat(iso_dt).replace(tzinfo=TZ)
        server.datetime = FDT
        sent.clear()
        try:
            await server._ponto_lembretes()
        finally:
            server.datetime = real_dt
        return list(sent)

    server.db, server._notify = DBP(), fake_notify
    out = {}
    try:
        D = "2026-12-02"  # quarta, sem feriado; batidas de 20/11 deixam a empresa "ativa" no ponto
        DB.ponto_batidas.delete_many({"func_id": FID, "data": D})
        DB.cobranca_avisos.delete_many({"key": {"$regex": "^ponto:TEST_ponto_f1:"}})
        out["antes_folga"] = await run(f"{D}T08:15:00")
        out["entrada"] = await run(f"{D}T08:21:00")
        out["entrada_dedupe"] = await run(f"{D}T09:00:00")
        _bat(D, "08:30")
        out["saida_cedo"] = await run(f"{D}T17:15:00")
        out["saida"] = await run(f"{D}T17:21:00")
        out["saida_dedupe"] = await run(f"{D}T18:00:00")
        _bat(D, "17:30")
        D2 = "2026-12-03"
        DB.ponto_batidas.delete_many({"func_id": FID, "data": D2})
        out["par_fechado_outro_dia_sem_batida_apos_saida"] = await run(f"{D2}T18:00:00")
        out["feriado_nacional"] = await run("2026-11-20T09:00:00")
        out["feriado_local"] = await run("2026-11-10T09:00:00")
        out["sabado"] = await run("2026-12-05T09:00:00")
        _put(lembretes=False)
        out["desligado"] = await run("2026-12-04T09:00:00")
        _put()
        out["religado"] = await run("2026-12-04T09:00:00")
    finally:
        server.db, server._notify = real_db, real_notify
        DB.ponto_batidas.delete_many({"func_id": FID, "data": {"$in": ["2026-12-02", "2026-12-03"]}})
    return out


@pytest.fixture(scope="module")
def lemb():
    return asyncio.run(_cenarios())


class TestLembretes:
    def test_antes_da_folga_nada(self, lemb):
        assert lemb["antes_folga"] == []

    def test_entrada_esquecida(self, lemb):
        assert lemb["entrada"] == ["Você esqueceu de bater o ponto?"]

    def test_entrada_uma_vez_por_dia(self, lemb):
        assert lemb["entrada_dedupe"] == []

    def test_saida(self, lemb):
        assert lemb["saida_cedo"] == [] and lemb["saida"] == ["Não esqueça de registrar a saída"] and lemb["saida_dedupe"] == []

    def test_sem_batida_apos_saida_nada(self, lemb):
        assert lemb["par_fechado_outro_dia_sem_batida_apos_saida"] == []

    def test_feriados_e_folga_nada(self, lemb):
        assert lemb["feriado_nacional"] == [] and lemb["feriado_local"] == [] and lemb["sabado"] == []

    def test_desligado(self, lemb):
        assert lemb["desligado"] == [] and lemb["religado"] == ["Você esqueceu de bater o ponto?"]
