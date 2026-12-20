# Iter412: escalas de trabalho (semanal, ciclo 12x36/6x1/4x2, turnos alternados), turno noturno que vira o dia,
# sequência de batidas no turno noturno (_pt_n_seq) e lembretes pela escala. Rodar com -n 0.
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
JPG = b"\xff\xd8\xff\xe0" + b"0" * 200 + b"\xff\xd9"
START = datetime.now(timezone.utc)
URL_J = f"{API}/folha/empresas/{EID}/funcionarios/{FID}/jornada"
MINE = []  # batida_ids criados


def _j(**kw):
    return requests.put(URL_J, headers=OWNER, json=kw)


def _bat(dia, h):
    bid = f"pb_TEST{uuid.uuid4().hex[:8]}"
    MINE.append(bid)
    DB.ponto_batidas.insert_one({"office_id": OID, "empresa_id": EID, "func_id": FID, "batida_id": bid, "data": dia, "hora": h,
                                 "em": datetime.fromisoformat(f"{dia}T{h}:00").replace(tzinfo=TZ), "nsr": 990000, "tipo": "x"})


def _esp(mes):
    r = requests.get(f"{API}/folha/empresas/{EID}/ponto/{FID}", params={"mes": mes}, headers=OWNER)
    assert r.status_code == 200, r.text
    e = r.json().get("espelho", r.json())
    return e, {d["data"]: d for d in e["dias"]}


def _clear():
    DB.ponto_batidas.delete_many({"batida_id": {"$in": MINE}})
    MINE.clear()


@pytest.fixture(scope="module", autouse=True)
def seed():
    yield
    _clear()
    DB.folha_funcionarios.update_one({"func_id": FID}, {"$unset": {"jornada": ""}})
    DB.ponto_dias.delete_many({"func_id": FID})
    DB.ponto_banco.delete_many({"func_id": FID})
    DB.cobranca_avisos.delete_many({"key": {"$regex": "^ponto:TEST_ponto_f1:"}})


# ---- PUT jornada: tipos e validação
class TestJornadaPut:
    def test_semanal(self):
        r = _j(tipo="semanal", entrada="08:00", saida="17:00", intervalo=60, dias=[0, 1, 2, 3, 4])
        assert r.status_code == 200 and r.json()["minutos_dia"] == 480 and "08:00–17:00" in r.json()["descricao"]

    def test_ciclo_12x36_noite(self):
        r = _j(tipo="ciclo", entrada="19:00", saida="07:00", intervalo=60, trabalha=1, folga=1, inicio="2026-10-01")
        assert r.status_code == 200, r.text
        assert r.json()["minutos_dia"] == 660 and r.json()["descricao"] == "Escala 12x36: 19:00–07:00 desde 01/10/2026"
        j = DB.folha_funcionarios.find_one({"func_id": FID})["jornada"]
        assert j["tipo"] == "ciclo" and j["trabalha"] == 1 and j["inicio"] == "2026-10-01"

    def test_ciclo_6x1(self):
        r = _j(tipo="ciclo", entrada="08:00", saida="16:20", intervalo=60, trabalha=6, folga=1, inicio="2026-10-01")
        assert r.status_code == 200 and r.json()["minutos_dia"] == 440 and "6x1" in r.json()["descricao"]

    def test_alternado(self):
        r = _j(tipo="alternado", entrada="00:00", saida="01:00", intervalo=0, dias=[0, 1, 2, 3, 4], inicio="2026-10-05",
               turnos=[{"entrada": "06:00", "saida": "14:00", "intervalo": 60}, {"entrada": "14:00", "saida": "22:00", "intervalo": 60}])
        assert r.status_code == 200, r.text
        assert r.json()["minutos_dia"] == 420 and "06:00–14:00 / 14:00–22:00" in r.json()["descricao"]
        j = DB.folha_funcionarios.find_one({"func_id": FID})["jornada"]
        assert j["entrada"] == "06:00" and len(j["turnos"]) == 2

    @pytest.mark.parametrize("body,code", [
        ({"tipo": "ciclo", "entrada": "07:00", "saida": "19:00", "trabalha": 1, "folga": 1}, "PO-17"),
        ({"tipo": "ciclo", "entrada": "07:00", "saida": "19:00", "inicio": "2026-10-01", "folga": 1}, "PO-18"),
        ({"tipo": "ciclo", "entrada": "07:00", "saida": "19:00", "inicio": "2026-10-01", "trabalha": 1}, "PO-18"),
        ({"tipo": "alternado", "entrada": "06:00", "saida": "14:00", "inicio": "2026-10-05", "turnos": [{"entrada": "06:00", "saida": "14:00"}]}, "PO-19"),
        ({"tipo": "semanal", "entrada": "08:00", "saida": "17:00", "dias": []}, "PO-20"),
        ({"tipo": "alternado", "entrada": "06:00", "saida": "14:00", "dias": [], "inicio": "2026-10-05",
          "turnos": [{"entrada": "06:00", "saida": "14:00"}, {"entrada": "14:00", "saida": "22:00"}]}, "PO-20"),
        ({"tipo": "ciclo", "entrada": "07:00", "saida": "19:00", "trabalha": 1, "folga": 1, "inicio": "2026-02-30"}, "PO-08"),
        ({"tipo": "semanal", "entrada": "08:00", "saida": "17:00", "dias": [7]}, "PO-07"),
        ({"tipo": "semanal", "entrada": "08:00", "saida": "08:30", "intervalo": 60}, "PO-07"),
    ])
    def test_validacao(self, body, code):
        r = _j(**body)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == code, r.text

    @pytest.mark.parametrize("body", [{"tipo": "ciclo", "trabalha": 15, "folga": 1, "inicio": "2026-10-01"}, {"tipo": "xpto"},
                                      {"tipo": "alternado", "inicio": "2026-10-05", "turnos": [{"entrada": "06:00", "saida": "14:00"}] * 5}])
    def test_pydantic_422(self, body):
        assert _j(entrada="07:00", saida="19:00", **body).status_code == 422


# ---- Espelho pela escala
class TestEspelhoEscala:
    def test_12x36_dia_domingo_feriado(self):
        _clear()
        assert _j(tipo="ciclo", entrada="07:00", saida="19:00", intervalo=60, trabalha=1, folga=1, inicio="2026-10-01").status_code == 200
        # 11/10 dom dentro da escala; 18/10 dom fora; 12/10 feriado (folga na escala) trabalhado
        for h in ("07:00", "12:00", "13:00", "19:30"):
            _bat("2026-10-11", h)
        for h in ("08:00", "12:00"):
            _bat("2026-10-18", h)
            _bat("2026-10-12", h)
        for h in ("07:00", "12:00", "13:00", "19:00"):
            _bat("2026-10-03", h)
        e, d = _esp("2026-10")
        assert "12x36" in e["descricao"]
        assert d["2026-10-01"]["previsto"] == 660 and d["2026-10-01"]["situacao"] == "falta" and d["2026-10-01"]["turno"] == "07:00–19:00"
        assert d["2026-10-02"]["previsto"] == 0 and d["2026-10-02"]["situacao"] == "folga" and d["2026-10-02"]["turno"] is None
        assert d["2026-10-03"]["situacao"] == "ok"
        assert d["2026-10-11"]["extra50"] == 30 and d["2026-10-11"]["extra100"] == 0, d["2026-10-11"]
        assert d["2026-10-18"]["extra100"] == 240 and d["2026-10-18"]["extra50"] == 0, d["2026-10-18"]
        assert d["2026-10-12"]["extra100"] == 240 and "feriado trabalhado" in d["2026-10-12"]["situacao"]
        trabalho = [k for k, v in d.items() if v["turno"]]
        assert len(trabalho) == 16  # dias ímpares de outubro

    def test_antes_do_inicio_nao_conta(self):
        _clear()
        assert _j(tipo="ciclo", entrada="07:00", saida="19:00", intervalo=60, trabalha=1, folga=1, inicio="2026-10-15").status_code == 200
        e, d = _esp("2026-10")
        assert all(d[f"2026-10-{x:02d}"]["previsto"] == 0 and d[f"2026-10-{x:02d}"]["situacao"] in ("folga", "feriado: Nossa Senhora Aparecida") for x in range(1, 15))
        assert d["2026-10-15"]["previsto"] == 660 and d["2026-10-16"]["previsto"] == 0

    def test_noturno_agrupa_madrugada(self):
        _clear()
        assert _j(tipo="ciclo", entrada="19:00", saida="07:00", intervalo=60, trabalha=1, folga=1, inicio="2026-10-01").status_code == 200
        for dia, h in (("2026-10-01", "19:00"), ("2026-10-01", "23:00"), ("2026-10-02", "00:00"), ("2026-10-02", "07:05")):
            _bat(dia, h)
        e, d = _esp("2026-10")
        assert d["2026-10-01"]["batidas"] == ["19:00", "23:00", "00:00+1", "07:05+1"]
        assert d["2026-10-01"]["situacao"] == "ok" and d["2026-10-01"]["trabalhado"] == 665 and d["2026-10-01"]["turno"] == "19:00–07:00"
        assert d["2026-10-02"]["batidas"] == [] and d["2026-10-02"]["situacao"] == "folga"

    def test_noturno_virada_do_mes(self):
        """31/10 é dia de trabalho (1º dia 01/10): batidas da madrugada de 01/11 devem fechar o turno de 31/10."""
        _clear()
        assert _j(tipo="ciclo", entrada="19:00", saida="07:00", intervalo=60, trabalha=1, folga=1, inicio="2026-10-01").status_code == 200
        for dia, h in (("2026-10-31", "19:00"), ("2026-10-31", "23:00"), ("2026-11-01", "00:00"), ("2026-11-01", "07:00")):
            _bat(dia, h)
        _, out = _esp("2026-10")
        _, nov = _esp("2026-11")
        print("31/10:", out["2026-10-31"]["batidas"], out["2026-10-31"]["situacao"], "| 01/11:", nov["2026-11-01"]["batidas"], nov["2026-11-01"]["situacao"],
              nov["2026-11-01"]["extra50"], nov["2026-11-01"]["extra100"])
        assert out["2026-10-31"]["situacao"] == "ok", out["2026-10-31"]
        assert nov["2026-11-01"]["batidas"] == [] and nov["2026-11-01"]["extra100"] == 0, nov["2026-11-01"]

    def test_alternado_semanas(self):
        _clear()
        assert _j(tipo="alternado", entrada="06:00", saida="14:00", intervalo=60, dias=[0, 1, 2, 3, 4], inicio="2026-10-07",
                  turnos=[{"entrada": "06:00", "saida": "14:00", "intervalo": 60}, {"entrada": "14:00", "saida": "22:00", "intervalo": 60},
                          {"entrada": "22:00", "saida": "06:00", "intervalo": 60}]).status_code == 200
        _bat("2026-10-21", "22:00")
        _bat("2026-10-22", "06:00")
        e, d = _esp("2026-10")
        assert d["2026-10-05"]["turno"] == "06:00–14:00"  # mesma semana do início (qua 07/10)
        assert d["2026-10-13"]["turno"] == "14:00–22:00" and d["2026-10-20"]["turno"] == "22:00–06:00" and d["2026-10-27"]["turno"] == "06:00–14:00"
        assert d["2026-10-01"]["turno"] == "22:00–06:00"  # semana anterior = último turno
        assert d["2026-10-10"]["turno"] is None and d["2026-10-10"]["situacao"] == "folga"
        assert d["2026-10-21"]["batidas"] == ["22:00", "06:00+1"] and d["2026-10-21"]["trabalhado"] == 480
        print("22/10:", d["2026-10-22"]["batidas"], d["2026-10-22"]["situacao"])


# ---- POST batida: turno noturno continua a sequência na madrugada (relógio real)
class TestSeqNoturna:
    def test_sequencia(self):
        _clear()
        agora = datetime.now(TZ)
        if agora.hour * 60 + agora.minute > 7 * 60 + 360:
            pytest.skip("depois das 13h não dá para testar a madrugada com relógio real")
        ontem, hoje = (agora.date() - timedelta(days=1)).isoformat(), agora.date().isoformat()
        assert _j(tipo="ciclo", entrada="19:00", saida="07:00", intervalo=60, trabalha=1, folga=1, inicio=ontem).status_code == 200
        _bat(ontem, "19:00")
        r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"})
        if r.status_code != 200:
            pytest.skip("login funcionário falhou")
        ft = {"Authorization": f"Bearer {r.json()['session_token']}"}
        g = requests.get(f"{API}/portal-funcionario/{FID}/ponto", params={"mes": hoje[:7]}, headers=ft).json()
        assert g["proxima"] == "saída para almoço"
        tipos = []
        for _ in range(3):
            DB.folha_funcionarios.update_one({"func_id": FID}, {"$set": {"ponto_ult": datetime.now(timezone.utc) - timedelta(minutes=5)}})
            p = requests.post(f"{API}/portal-funcionario/{FID}/ponto", headers=ft, data={"lat": "-23.55", "lng": "-46.63"}, files={"selfie": ("s.jpg", JPG, "image/jpeg")})
            assert p.status_code == 200, p.text
            MINE.append(p.json()["batida_id"])
            tipos.append(p.json()["tipo"])
        assert tipos == ["saída para almoço", "volta do almoço", "saída"], tipos
        g = requests.get(f"{API}/portal-funcionario/{FID}/ponto", params={"mes": hoje[:7]}, headers=ft).json()
        dd = {d["data"]: d for d in g["espelho"]["dias"]}
        assert len(dd[ontem]["batidas"]) == 4 and all(b.endswith("+1") for b in dd[ontem]["batidas"][1:])
        assert dd[hoje]["batidas"] == [] and dd[hoje]["turno"] is None and "12x36" in g["espelho"]["descricao"]
        _clear()
        u = DB.users.find_one({"email": "teste@inssfacil.com"}, {"user_id": 1})
        DB.notifications.delete_many({"user_id": u["user_id"], "created_at": {"$gte": START}})


# ---- lembretes pela escala (relógio falso, _notify simulado)
async def _lembretes():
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
        DB.folha_funcionarios.update_one({"func_id": FID}, {"$set": {"jornada": {"tipo": "ciclo", "entrada": "19:00", "saida": "07:00", "intervalo": 60, "trabalha": 1, "folga": 1,
                                                                                 "inicio": "2026-12-02", "dias": [0, 1, 2, 3, 4], "turnos": []}}})
        _bat("2026-11-25", "08:00")  # empresa "ativa"
        out["noite_antes"] = await run("2026-12-02T19:15:00")
        out["noite_entrada"] = await run("2026-12-02T19:21:00")
        _bat("2026-12-02", "19:25")
        out["noite_sem_saida_23h"] = await run("2026-12-02T23:50:00")
        out["folga_manha"] = await run("2026-12-03T09:00:00")
        out["folga_noite"] = await run("2026-12-03T20:00:00")
        # 4x2 noturna: dias seguidos; a madrugada de 08/12 tem a saída do turno de 07/12
        DB.folha_funcionarios.update_one({"func_id": FID}, {"$set": {"jornada.trabalha": 4, "jornada.folga": 2, "jornada.entrada": "22:00", "jornada.saida": "06:00",
                                                                     "jornada.inicio": "2026-12-07"}})
        _bat("2026-12-07", "22:00")
        _bat("2026-12-08", "06:00")
        out["4x2_noite_seguinte_entrada"] = await run("2026-12-08T22:30:00")
        f = DB.folha_funcionarios.find_one({"func_id": FID}, {"_id": 0})
        out["seq_madrugada"] = await server._pt_n_seq(f, real_dt(2026, 12, 8, 5, 50, tzinfo=TZ))  # antes da saída: continua o turno de 07/12
        out["seq_2a_noite"] = await server._pt_n_seq(f, real_dt(2026, 12, 8, 22, 5, tzinfo=TZ))  # entrada da 2ª noite seguida
    finally:
        server.db, server._notify = real_db, real_notify
        DB.cobranca_avisos.delete_many({"key": {"$regex": "^ponto:TEST_ponto_f1:"}})
    return out


@pytest.fixture(scope="module")
def lemb():
    _clear()
    out = asyncio.run(_lembretes())
    print("LEMBRETES", out)
    return out


class TestLembretesEscala:
    def test_noite_entrada(self, lemb):
        assert lemb["noite_antes"] == [] and lemb["noite_entrada"] == ["Você esqueceu de bater o ponto?"]

    def test_noite_sem_aviso_saida(self, lemb):
        assert lemb["noite_sem_saida_23h"] == []

    def test_folga_sem_aviso(self, lemb):
        assert lemb["folga_manha"] == [] and lemb["folga_noite"] == []

    def test_noturno_dias_seguidos(self, lemb):
        assert lemb["4x2_noite_seguinte_entrada"] == ["Você esqueceu de bater o ponto?"], lemb


class TestSeqNoturnaDiasSeguidos:
    def test_madrugada_continua(self, lemb):
        assert lemb["seq_madrugada"] == 2  # 22:00 de 07/12 + 06:00 de 08/12 (já plantada) = mesmo turno

    def test_segunda_noite_comeca_em_entrada(self, lemb):
        """Escala noturna em dias seguidos (4x2 22:00-06:00): a batida das 06:00 de 08/12 é do turno de 07/12; às 22:05 a próxima deve ser 'entrada'."""
        assert lemb["seq_2a_noite"] == 0, lemb["seq_2a_noite"]
