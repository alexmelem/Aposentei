# Iter410: ponto sem preenchimento (só bater + selfie + local), divergências automáticas, justificar/desfazer, tolerância,
# banco de horas (lançar/acertar), relatório PDF e endpoints de ajuste do funcionário removidos.
import json
import os
import uuid
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
EID, FID = "TEST_ponto_emp", "TEST_ponto_f1"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
S = json.load(open("/tmp/iter336.json"))
OID = S["owner"]["office_id"]
OWNER = {"Authorization": f"Bearer {S['owner']['token']}"}
TZ = ZoneInfo("America/Sao_Paulo")
HOJE = datetime.now(TZ).date()
_p = HOJE.replace(day=1) - timedelta(days=1)
P = f"{_p.year}-{_p.month:02d}"  # mês anterior: espelho com batidas plantadas
JPG = b"\xff\xd8\xff\xe0" + b"0" * 200 + b"\xff\xd9"
START = datetime.now(timezone.utc)
SEQ = ["entrada", "saída para almoço", "volta do almoço", "saída"]


def _uteis():
    d, out = _p.replace(day=1), []
    while d.month == _p.month:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


U = _uteis()
DIAS = {"extra": U[1], "atraso": U[2], "faltando": U[3], "curto": U[4], "ok": U[5]}
MARCAS = {DIAS["extra"]: ["08:00", "12:00", "13:00", "18:00"], DIAS["atraso"]: ["08:30", "12:00", "13:00", "17:00"],
          DIAS["faltando"]: ["08:00", "12:00", "13:00"], DIAS["curto"]: ["08:00", "12:00", "12:30", "17:30"], DIAS["ok"]: ["08:05", "12:00", "13:00", "17:00"]}


def _unlock():
    DB.folha_funcionarios.update_one({"func_id": FID}, {"$set": {"ponto_ult": datetime.now(timezone.utc) - timedelta(minutes=5)}})


def _local(**kw):
    body = {"lat": -23.55, "lng": -46.63, "raio_m": 200, "endereco": "TEST_Rua A, 1", "tolerancia_min": 10, "banco_horas": False, **kw}
    return requests.put(f"{API}/folha/empresas/{EID}/ponto/local", headers=OWNER, json=body)


def _emp(mes=P):
    r = requests.get(f"{API}/folha/empresas/{EID}/ponto?mes={mes}", headers=OWNER)
    assert r.status_code == 200, r.text
    return r.json()


def _func(mes=P):
    return next(x for x in _emp(mes)["funcionarios"] if x["func_id"] == FID)


def _det(mes=P):
    r = requests.get(f"{API}/folha/empresas/{EID}/ponto/{FID}?mes={mes}", headers=OWNER)
    assert r.status_code == 200, r.text
    return {d["data"]: d for d in r.json()["espelho"]["dias"]}


def _lanc(comp=P):
    return (DB.folha_competencias.find_one({"office_id": OID, "empresa_id": EID, "competencia": comp}) or {}).get("lancamentos", {}).get(FID, {})


@pytest.fixture(scope="module", autouse=True)
def seed():
    assert _local().status_code == 200
    DB.ponto_batidas.delete_many({"func_id": FID, "data": {"$regex": f"^{P}-"}})
    n = 900000
    for dia, hs in MARCAS.items():
        for h in hs:
            n += 1
            DB.ponto_batidas.insert_one({"office_id": OID, "empresa_id": EID, "func_id": FID, "batida_id": f"pb_TEST{uuid.uuid4().hex[:8]}", "data": dia, "hora": h,
                                         "em": datetime.fromisoformat(f"{dia}T{h}:00").replace(tzinfo=TZ), "nsr": n, "tipo": "x"})
    yield
    DB.ponto_dias.delete_many({"func_id": FID})
    DB.ponto_banco.delete_many({"func_id": FID})
    _local()


@pytest.fixture(scope="module")
def ft():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"})
    if r.status_code != 200:
        pytest.skip(f"login funcionário falhou {r.status_code}")
    yield {"Authorization": f"Bearer {r.json()['session_token']}"}
    u = DB.users.find_one({"email": "teste@inssfacil.com"}, {"user_id": 1})
    DB.notifications.delete_many({"user_id": u["user_id"], "created_at": {"$gte": START}})


class TestFuncionarioBater:
    def test_sem_local_422_po12(self, ft):
        _unlock()
        r = requests.post(f"{API}/portal-funcionario/{FID}/ponto", headers=ft, files={"selfie": ("s.jpg", JPG, "image/jpeg")})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PO-12", r.text

    def test_sem_selfie_422_po02(self, ft):
        _unlock()
        r = requests.post(f"{API}/portal-funcionario/{FID}/ponto", headers=ft, data={"lat": "-23.55", "lng": "-46.63"})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PO-02", r.text

    def test_sequencia_do_dia_e_trava(self, ft):
        DB.ponto_batidas.delete_many({"func_id": FID, "data": HOJE.isoformat()})
        g = requests.get(f"{API}/portal-funcionario/{FID}/ponto?mes={HOJE.strftime('%Y-%m')}", headers=ft).json()
        assert g["hoje"] == HOJE.isoformat() and g["proxima"] == "entrada" and g["banco"] is None
        for i, esperado in enumerate(SEQ + ["entrada extra", "saída extra"]):
            _unlock()
            r = requests.post(f"{API}/portal-funcionario/{FID}/ponto", headers=ft, data={"lat": "-23.55", "lng": "-46.63", "precisao": "8"},
                              files={"selfie": ("s.jpg", JPG, "image/jpeg")})
            assert r.status_code == 200 and r.json()["tipo"] == esperado, (i, r.text)
            assert r.json()["fora_do_local"] is False
        r2 = requests.post(f"{API}/portal-funcionario/{FID}/ponto", headers=ft, data={"lat": "-23.55", "lng": "-46.63"}, files={"selfie": ("s.jpg", JPG, "image/jpeg")})
        assert r2.status_code == 429 and r2.json()["detail"]["codigo"] == "PO-04"
        DB.ponto_batidas.delete_many({"func_id": FID, "data": HOJE.isoformat()})

    def test_ajustes_funcionario_removidos(self, ft):
        r = requests.post(f"{API}/portal-funcionario/{FID}/ponto/ajustes", headers=ft, json={"data": DIAS["ok"], "hora": "08:00", "motivo": "TEST_x"})
        assert r.status_code in (404, 405), r.status_code
        r = requests.post(f"{API}/folha/ponto/ajustes/pa_nao_existe", headers=OWNER, json={"aprovar": True})
        assert r.status_code in (404, 405), r.status_code


class TestEspelhoEmpresa:
    def test_divergencias_automaticas(self):
        d = _det()
        assert d[DIAS["extra"]]["situacao"] == "hora extra" and d[DIAS["extra"]]["extra50"] == 60 and d[DIAS["extra"]]["divergente"]
        assert d[DIAS["atraso"]]["atraso"] == 30 and d[DIAS["atraso"]]["divergente"]
        assert d[DIAS["faltando"]]["situacao"] == "batida faltando"
        assert "almoço curto" in d[DIAS["curto"]]["situacao"] and d[DIAS["curto"]]["extra50"] == 60
        assert d[DIAS["ok"]]["situacao"] == "ok" and not d[DIAS["ok"]]["divergente"]
        assert d[U[6]]["situacao"] == "falta"
        f = _func()
        assert f["totais"]["extra50"] == 120 and f["totais"]["atraso"] == 30 and f["totais"]["divergencias"] >= 4
        assert set(f["banco"]) >= {"credito_min", "debito_min", "saldo_min"}
        e = _emp()
        assert e["banco_horas"] is False and e["divergencias"] == sum(x["totais"]["divergencias"] for x in e["funcionarios"])

    def test_tolerancia_empresa(self):
        assert _local(tolerancia_min=40).status_code == 200
        d = _det()
        assert d[DIAS["atraso"]]["situacao"] == "ok" and d[DIAS["extra"]]["extra50"] == 60
        assert _local(tolerancia_min=61).status_code == 422
        assert _local().status_code == 200
        assert _det()[DIAS["atraso"]]["atraso"] == 30

    def test_justificar_desfazer(self):
        url = f"{API}/folha/empresas/{EID}/ponto/{FID}/dias/{DIAS['extra']}"
        r = requests.post(url, headers=OWNER, json={"decisao": "justificar", "motivo": "ab"})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PO-13"
        assert requests.post(url, headers=OWNER, json={"decisao": "aceitar"}).status_code == 422
        assert requests.post(url, headers=OWNER, json={"decisao": "justificar", "motivo": "TEST_reunião autorizada"}).status_code == 200
        dd = _det()[DIAS["extra"]]
        assert dd["decisao"] == "justificado" and dd["extra50"] == 0 and dd["motivo"] == "TEST_reunião autorizada"
        f = _func()
        assert f["totais"]["extra50"] == 60 and f["totais"]["justificados"] == 1
        assert requests.post(url, headers=OWNER, json={"decisao": "desfazer"}).status_code == 200
        assert _det()[DIAS["extra"]]["extra50"] == 60 and _func()["totais"]["justificados"] == 0

    def test_incluir_horario_faltando(self):
        r = requests.post(f"{API}/folha/empresas/{EID}/ponto/{FID}/abonar", headers=OWNER, json={"data": DIAS["faltando"], "hora": "17:00", "motivo": "TEST_esqueceu a saída"})
        assert r.status_code == 200, r.text
        assert _det()[DIAS["faltando"]]["situacao"] == "ok"
        DB.ponto_ajustes.delete_one({"ajuste_id": r.json()["ajuste_id"]})

    def test_relatorio_pdf(self):
        r = requests.get(f"{API}/folha/empresas/{EID}/ponto-relatorio.pdf?mes={P}", headers=OWNER)
        assert r.status_code == 200 and r.content[:4] == b"%PDF" and "pdf" in r.headers.get("content-type", "")


class TestLancarBanco:
    def test_lancar_sem_banco(self):
        r = requests.post(f"{API}/folha/empresas/{EID}/ponto/{P}/lancar", headers=OWNER)
        assert r.status_code == 200, r.text
        f = _func()
        lanc = _lanc()
        assert lanc["he50"] == f["folha"]["he50"] == 2.0 and lanc["atrasos_horas"] == 0.5 and lanc["faltas_dias"] == f["totais"]["faltas"]
        assert not DB.ponto_banco.find_one({"func_id": FID})

    def test_lancar_com_banco_nao_duplica(self, ft):
        assert _local(banco_horas=True).status_code == 200
        for _ in range(2):
            assert requests.post(f"{API}/folha/empresas/{EID}/ponto/{P}/lancar", headers=OWNER).status_code == 200
        lanc = _lanc()
        assert lanc["he50"] == 0 and lanc["he100"] == 0 and lanc["atrasos_horas"] == 0 and lanc["faltas_dias"] > 0
        assert DB.ponto_banco.count_documents({"func_id": FID, "comp": P, "tipo": "mes"}) == 1
        b = _func()["banco"]
        assert b["credito_min"] == 120 and b["debito_min"] == 30 and b["saldo_min"] == 90
        assert _emp()["banco_horas"] is True
        g = requests.get(f"{API}/portal-funcionario/{FID}/ponto?mes={P}", headers=ft).json()
        assert g["banco"]["saldo_min"] == 90

    def test_acertar_banco(self):
        url = f"{API}/folha/empresas/{EID}/ponto/{FID}/banco/acertar"
        r = requests.post(url, headers=OWNER, json={"comp": P})
        assert r.status_code == 200 and r.json()["pago_horas"] == 1.5, r.text
        assert _lanc()["he50"] == 1.5 and _func()["banco"]["saldo_min"] == 0
        r = requests.post(url, headers=OWNER, json={"comp": P})
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "PO-14"

    def test_relancar_apos_acerto_preserva_pagamento(self):
        # Re-lançar o ponto depois do acerto não deveria apagar a HE paga pelo acerto do banco
        assert requests.post(f"{API}/folha/empresas/{EID}/ponto/{P}/lancar", headers=OWNER).status_code == 200
        assert _lanc()["he50"] == 1.5, f"acerto do banco perdido: lancamentos={_lanc()}"

    def test_justificar_mes_conferido_409(self):
        DB.folha_competencias.update_one({"office_id": OID, "empresa_id": EID, "competencia": P}, {"$set": {"status": "conferida"}})
        try:
            r = requests.post(f"{API}/folha/empresas/{EID}/ponto/{FID}/dias/{DIAS['atraso']}", headers=OWNER, json={"decisao": "justificar", "motivo": "TEST_conferida"})
            assert r.status_code == 409 and r.json()["detail"]["codigo"] == "PO-10"
        finally:
            DB.folha_competencias.update_one({"office_id": OID, "empresa_id": EID, "competencia": P}, {"$set": {"status": "aberta"}})
