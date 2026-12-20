# Iter413: retest das correções da iter412 — virada do mês/ano no turno noturno, noites seguidas (sequência e lembrete),
# campo 'atual' do GET ponto do funcionário (madrugada do turno noturno). Rodar com -n 0.
import asyncio
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
sys.path.insert(0, "/app/backend")

API = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
EID, FID = "TEST_ponto_emp", "TEST_ponto_f1"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
S = json.load(open("/tmp/iter336.json"))
OID = S["owner"]["office_id"]
OWNER = {"Authorization": f"Bearer {S['owner']['token']}"}
TZ = ZoneInfo("America/Sao_Paulo")
START = datetime.now(timezone.utc)
URL_J = f"{API}/folha/empresas/{EID}/funcionarios/{FID}/jornada"
MINE, AJ = [], []


def _j(**kw):
    r = requests.put(URL_J, headers=OWNER, json=kw)
    assert r.status_code == 200, r.text
    return r.json()


def _bat(dia, h):
    bid = f"pb_TEST{uuid.uuid4().hex[:8]}"
    MINE.append(bid)
    DB.ponto_batidas.insert_one({"office_id": OID, "empresa_id": EID, "func_id": FID, "batida_id": bid, "data": dia, "hora": h,
                                 "em": datetime.fromisoformat(f"{dia}T{h}:00").replace(tzinfo=TZ), "nsr": 990000, "tipo": "x"})


def _esp(mes):
    r = requests.get(f"{API}/folha/empresas/{EID}/ponto/{FID}", params={"mes": mes}, headers=OWNER)
    assert r.status_code == 200, r.text
    e = r.json()["espelho"]
    return e, {d["data"]: d for d in e["dias"]}


def _clear():
    DB.ponto_batidas.delete_many({"batida_id": {"$in": MINE}})
    DB.ponto_ajustes.delete_many({"ajuste_id": {"$in": AJ}})
    MINE.clear()
    AJ.clear()


@pytest.fixture(scope="module")
def func_h():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"})
    if r.status_code != 200:
        pytest.skip("login funcionário falhou")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def seed():
    yield
    _clear()
    DB.folha_funcionarios.update_one({"func_id": FID}, {"$unset": {"jornada": ""}})
    DB.ponto_dias.delete_many({"func_id": FID})
    DB.ponto_banco.delete_many({"func_id": FID})
    DB.cobranca_avisos.delete_many({"key": {"$regex": "^ponto:TEST_ponto_f1:"}})


# ---- virada do mês / ano
class TestViradaMes:
    def test_out_nov_empresa(self):
        _clear()
        _j(tipo="ciclo", entrada="19:00", saida="07:00", intervalo=60, trabalha=1, folga=1, inicio="2026-10-01")
        for dia, h in (("2026-10-31", "19:00"), ("2026-10-31", "23:00"), ("2026-11-01", "00:00"), ("2026-11-01", "07:00")):
            _bat(dia, h)
        e, out = _esp("2026-10")
        assert out["2026-10-31"]["batidas"] == ["19:00", "23:00", "00:00+1", "07:00+1"], out["2026-10-31"]
        assert out["2026-10-31"]["situacao"] == "ok" and out["2026-10-31"]["atraso"] == 0 and out["2026-10-31"]["trabalhado"] == 660
        assert "2026-11-01" not in out
        n, nov = _esp("2026-11")
        assert nov["2026-11-01"]["batidas"] == [] and nov["2026-11-01"]["extra100"] == 0 and nov["2026-11-01"]["situacao"] == "folga"
        assert "2026-10-31" not in nov and n["totais"]["extra100"] == 0 and n["totais"]["trabalhado"] == 0

    def test_out_nov_portal(self, func_h):
        r = requests.get(f"{API}/portal-funcionario/{FID}/ponto", params={"mes": "2026-11"}, headers=func_h)
        assert r.status_code == 200, r.text
        d = {x["data"]: x for x in r.json()["espelho"]["dias"]}
        assert d["2026-11-01"]["batidas"] == [] and d["2026-11-01"]["extra100"] == 0
        r = requests.get(f"{API}/portal-funcionario/{FID}/ponto", params={"mes": "2026-10"}, headers=func_h)
        d = {x["data"]: x for x in r.json()["espelho"]["dias"]}
        assert d["2026-10-31"]["situacao"] == "ok"

    def test_virada_ano_feriado(self):
        """31/12 noite -> 01/01 (feriado): madrugada fecha 31/12; janeiro não tem 'feriado trabalhado'."""
        _clear()
        _j(tipo="ciclo", entrada="19:00", saida="07:00", intervalo=60, trabalha=1, folga=1, inicio="2026-12-31")
        for dia, h in (("2026-12-31", "19:00"), ("2026-12-31", "23:00"), ("2027-01-01", "00:00"), ("2027-01-01", "07:00")):
            _bat(dia, h)
        _, dez = _esp("2026-12")
        assert dez["2026-12-31"]["situacao"] == "ok" and dez["2026-12-31"]["trabalhado"] == 660, dez["2026-12-31"]
        _, jan = _esp("2027-01")
        assert jan["2027-01-01"]["batidas"] == [] and jan["2027-01-01"]["extra100"] == 0, jan["2027-01-01"]
        assert "trabalhado" not in jan["2027-01-01"]["situacao"]

    def test_dia_1_diurno_nao_vaza(self):
        """Turno diurno: batidas do dia 1 do mês seguinte e da véspera não entram no mês."""
        _clear()
        _j(tipo="semanal", entrada="08:00", saida="17:00", intervalo=60, dias=[0, 1, 2, 3, 4, 5, 6])
        for h in ("08:00", "12:00", "13:00", "17:00"):
            _bat("2026-10-31", h)
            _bat("2026-12-01", h)
        e, nov = _esp("2026-11")
        assert sorted(nov) == [f"2026-11-{x:02d}" for x in range(1, 31)]
        assert nov["2026-11-01"]["batidas"] == [] and nov["2026-11-30"]["batidas"] == []

    def test_ajuste_madrugada_dia1(self):
        """Ajuste aprovado da saída 07:00 em 01/11 (turno de 31/10): deveria fechar 31/10 no espelho de outubro."""
        _clear()
        _j(tipo="ciclo", entrada="19:00", saida="07:00", intervalo=60, trabalha=1, folga=1, inicio="2026-10-01")
        for dia, h in (("2026-10-31", "19:00"), ("2026-10-31", "23:00"), ("2026-11-01", "00:00")):
            _bat(dia, h)
        aid = f"aj_TEST{uuid.uuid4().hex[:8]}"
        AJ.append(aid)
        DB.ponto_ajustes.insert_one({"ajuste_id": aid, "office_id": OID, "empresa_id": EID, "func_id": FID, "data": "2026-11-01", "hora": "07:00",
                                     "motivo": "TEST_esqueci", "status": "aprovado"})
        _, out = _esp("2026-10")
        print("31/10 com ajuste 01/11:", out["2026-10-31"]["batidas"], out["2026-10-31"]["situacao"])
        assert out["2026-10-31"]["situacao"] == "ok", out["2026-10-31"]


# ---- noites seguidas (semanal 22:00-06:00) — sequência e lembrete com relógio falso
async def _noites():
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
        DB.cobranca_avisos.delete_many({"key": {"$regex": "^ponto:TEST_ponto_f1:"}})
        DB.folha_funcionarios.update_one({"func_id": FID}, {"$set": {"jornada": {"tipo": "semanal", "entrada": "22:00", "saida": "06:00", "intervalo": 60,
                                                                                 "dias": [0, 1, 2, 3, 4], "turnos": []}}})
        f = DB.folha_funcionarios.find_one({"func_id": FID}, {"_id": 0})
        # seg 07/12 noite completa (4 batidas), ter 08/12 madrugada
        for dia, h in (("2026-12-07", "22:00"), ("2026-12-08", "02:00"), ("2026-12-08", "03:00"), ("2026-12-08", "06:00")):
            _bat(dia, h)
        out["seq_0550"] = await server._pt_n_seq(f, real_dt(2026, 12, 8, 5, 50, tzinfo=TZ))
        out["seq_2205"] = await server._pt_n_seq(f, real_dt(2026, 12, 8, 22, 5, tzinfo=TZ))
        out["lemb_2230"] = await run("2026-12-08T22:30:00")
        out["lemb_2235_dup"] = await run("2026-12-08T22:35:00")
        _bat("2026-12-08", "22:05")
        out["seq_2210"] = await server._pt_n_seq(f, real_dt(2026, 12, 8, 22, 10, tzinfo=TZ))
        out["seq_0100_qua"] = await server._pt_n_seq(f, real_dt(2026, 12, 9, 1, 0, tzinfo=TZ))
        # 09/12 às 22:30 com a noite de 08/12 incompleta (só 22:05): lembrete de entrada da noite de 09/12
        out["lemb_0912"] = await run("2026-12-09T22:30:00")
        _, d = _esp("2026-12")
        out["esp_07"], out["esp_08"] = d["2026-12-07"], d["2026-12-08"]
    finally:
        server.db, server._notify = real_db, real_notify
        DB.cobranca_avisos.delete_many({"key": {"$regex": "^ponto:TEST_ponto_f1:"}})
    return out


@pytest.fixture(scope="module")
def noites():
    _clear()
    out = asyncio.run(_noites())
    print("NOITES", {k: v for k, v in out.items() if not k.startswith("esp")})
    return out


class TestNoitesSeguidas:
    def test_madrugada_continua(self, noites):
        assert noites["seq_0550"] == 4

    def test_segunda_noite_entrada(self, noites):
        assert noites["seq_2205"] == 0 and noites["seq_2210"] == 1

    def test_madrugada_da_segunda_noite(self, noites):
        assert noites["seq_0100_qua"] == 1  # 22:05 de 08/12 continua na madrugada de 09/12

    def test_lembrete_segunda_noite(self, noites):
        assert noites["lemb_2230"] == ["Você esqueceu de bater o ponto?"] and noites["lemb_2235_dup"] == []

    def test_lembrete_terceira_noite(self, noites):
        assert noites["lemb_0912"] == ["Você esqueceu de bater o ponto?"], noites["lemb_0912"]

    def test_espelho(self, noites):
        assert noites["esp_07"]["batidas"] == ["22:00", "02:00+1", "03:00+1", "06:00+1"] and noites["esp_07"]["situacao"] == "ok"
        assert noites["esp_08"]["batidas"] == ["22:05"]


# ---- GET ponto do funcionário: campo 'atual' (relógio real; só de madrugada/manhã)
class TestAtual:
    def test_atual_madrugada(self, func_h):
        _clear()
        agora = datetime.now(TZ)
        if agora.hour * 60 + agora.minute > 7 * 60 + 360:
            pytest.skip("depois das 13h")
        ontem, hoje = (agora.date() - timedelta(days=1)).isoformat(), agora.date().isoformat()
        _j(tipo="ciclo", entrada="19:00", saida="07:00", intervalo=60, trabalha=1, folga=1, inicio=ontem)
        for dia, h in ((ontem, "19:00"), (ontem, "23:00"), (hoje, "00:00")):
            _bat(dia, h)
        g = requests.get(f"{API}/portal-funcionario/{FID}/ponto", params={"mes": hoje[:7]}, headers=func_h).json()
        assert g["atual"] == {"ref": ontem, "batidas": ["19:00", "23:00", "00:00+1"], "turno": "19:00–07:00"}, g["atual"]
        assert g["proxima"] == "saída"

    def test_atual_diurno(self, func_h):
        _clear()
        hoje = datetime.now(TZ).date().isoformat()
        _j(tipo="semanal", entrada="08:00", saida="17:00", intervalo=60, dias=[0, 1, 2, 3, 4, 5, 6])
        _bat(hoje, "08:00")
        g = requests.get(f"{API}/portal-funcionario/{FID}/ponto", params={"mes": hoje[:7]}, headers=func_h).json()
        assert g["atual"] == {"ref": hoje, "batidas": ["08:00"], "turno": "08:00–17:00"} and g["proxima"] == "saída para almoço"

    def test_atual_folga(self, func_h):
        _clear()
        agora = datetime.now(TZ)
        _j(tipo="ciclo", entrada="07:00", saida="19:00", intervalo=60, trabalha=1, folga=1, inicio=(agora.date() - timedelta(days=1)).isoformat())
        g = requests.get(f"{API}/portal-funcionario/{FID}/ponto", params={"mes": agora.date().isoformat()[:7]}, headers=func_h).json()
        assert g["atual"]["ref"] == agora.date().isoformat() and g["atual"]["turno"] is None and g["proxima"] == "entrada"
        _clear()
        u = DB.users.find_one({"email": "teste@inssfacil.com"}, {"user_id": 1})
        DB.notifications.delete_many({"user_id": u["user_id"], "created_at": {"$gte": START}})
