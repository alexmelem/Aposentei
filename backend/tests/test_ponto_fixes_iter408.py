# Iter408 RETEST of ponto fixes: PO-08 data inexistente, PO-09/PO-10 abono, sem_local, trava atômica, hora duplicada, RPA e-mail
import json
import os
import threading
from datetime import datetime, timedelta, timezone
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
HOJE = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
JPG = b"\xff\xd8\xff\xe0" + b"0" * 200 + b"\xff\xd9"
START = datetime.now(timezone.utc)


def _unlock():
    DB.folha_funcionarios.update_one({"func_id": FID}, {"$set": {"ponto_ult": datetime.now(timezone.utc) - timedelta(minutes=5)}})


@pytest.fixture(scope="module")
def ft():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"})
    if r.status_code != 200:
        pytest.skip(f"login funcionário falhou {r.status_code}")
    yield {"Authorization": f"Bearer {r.json()['session_token']}"}
    u = DB.users.find_one({"email": "teste@inssfacil.com"}, {"user_id": 1})
    DB.notifications.delete_many({"user_id": u["user_id"], "created_at": {"$gte": START}, "title": {"$regex": "^Ajuste de ponto"}})


def _bater(ft, lat=None, lng=None):
    data = {}
    if lat is not None:
        data = {"lat": str(lat), "lng": str(lng), "precisao": "10"}
    return requests.post(f"{API}/portal-funcionario/{FID}/ponto", headers=ft, data=data, files={"selfie": ("s.jpg", JPG, "image/jpeg")})


class TestDatas:
    def test_justificar_data_inexistente_po08(self, ft):  # iter410: ajuste do funcionário removido
        r = requests.post(f"{API}/folha/empresas/{EID}/ponto/{FID}/dias/2026-11-31", headers=OWNER, json={"decisao": "justificar", "motivo": "TEST_data invalida"})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PO-08", r.text

    def test_abonar_data_inexistente_po08(self):
        r = requests.post(f"{API}/folha/empresas/{EID}/ponto/{FID}/abonar", headers=OWNER, json={"data": "2026-02-30", "hora": None, "motivo": "TEST_x"})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PO-08", r.text

    @pytest.mark.parametrize("delta", [-121, -2000, 61, 400])
    def test_abonar_fora_da_janela_po09(self, delta):
        d = (HOJE + timedelta(days=delta)).isoformat()
        r = requests.post(f"{API}/folha/empresas/{EID}/ponto/{FID}/abonar", headers=OWNER, json={"data": d, "hora": None, "motivo": "TEST_fora"})
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PO-09", f"{d} {r.status_code} {r.text}"

    @pytest.mark.parametrize("delta", [-119, 59])
    def test_abonar_dentro_da_janela_ok(self, delta):
        d = (HOJE + timedelta(days=delta)).isoformat()
        r = requests.post(f"{API}/folha/empresas/{EID}/ponto/{FID}/abonar", headers=OWNER, json={"data": d, "hora": None, "motivo": "TEST_dentro"})
        assert r.status_code == 200 and r.json()["ajuste_id"], f"{d} {r.status_code} {r.text}"
        assert DB.ponto_ajustes.find_one({"ajuste_id": r.json()["ajuste_id"], "status": "aprovado"})


class TestFolhaFechada:
    COMP = (HOJE.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")  # mês anterior

    def test_abonar_e_aprovar_em_mes_conferido_po10(self, ft):
        DB.folha_competencias.update_one({"office_id": OID, "empresa_id": EID, "competencia": self.COMP},
                                         {"$set": {"office_id": OID, "empresa_id": EID, "competencia": self.COMP, "status": "conferida"}}, upsert=True)
        dia = f"{self.COMP}-25"
        r = requests.post(f"{API}/folha/empresas/{EID}/ponto/{FID}/abonar", headers=OWNER, json={"data": dia, "hora": "09:00", "motivo": "TEST_conf"})
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "PO-10", r.text
        j = requests.post(f"{API}/folha/empresas/{EID}/ponto/{FID}/dias/{dia}", headers=OWNER, json={"decisao": "justificar", "motivo": "TEST_conf"})
        assert j.status_code == 409 and j.json()["detail"]["codigo"] == "PO-10", j.text
        DB.folha_competencias.update_one({"office_id": OID, "empresa_id": EID, "competencia": self.COMP}, {"$set": {"status": "fechada"}})
        r2 = requests.post(f"{API}/folha/empresas/{EID}/ponto/{FID}/abonar", headers=OWNER, json={"data": dia, "hora": None, "motivo": "TEST_fech"})
        assert r2.status_code == 409, r2.text
        DB.folha_competencias.update_one({"office_id": OID, "empresa_id": EID, "competencia": self.COMP}, {"$set": {"status": "aberta"}})

class TestBatidas:
    def test_sem_local_rejeitado_po12(self, ft):  # iter410: localização obrigatória
        _unlock()
        r = _bater(ft)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PO-12", r.text

    def test_com_local_ok(self, ft):
        _unlock()
        r = _bater(ft, -23.55, -46.63)
        assert r.status_code == 200 and r.json()["fora_do_local"] is False and r.json()["lat"] == -23.55, r.text

    def test_trava_atomica_dois_toques(self, ft):
        _unlock()
        antes = DB.ponto_batidas.count_documents({"func_id": FID})
        res = []
        ts = [threading.Thread(target=lambda: res.append(_bater(ft, -23.55, -46.63).status_code)) for _ in range(3)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        assert sorted(res) == [200, 429, 429], res
        assert DB.ponto_batidas.count_documents({"func_id": FID}) == antes + 1

    def test_incluir_hora_ja_batida_nao_duplica(self, ft):  # iter410: a empresa inclui o horário
        _unlock()
        b = _bater(ft, -23.55, -46.63)
        assert b.status_code == 200, b.text
        hora, dia = b.json()["hora"], b.json()["data"]
        a = requests.post(f"{API}/folha/empresas/{EID}/ponto/{FID}/abonar", headers=OWNER, json={"data": dia, "hora": hora, "motivo": "TEST_hora repetida"})
        assert a.status_code == 200, a.text
        g = requests.get(f"{API}/portal-funcionario/{FID}/ponto", headers=ft, params={"mes": dia[:7]}).json()
        d = next(x for x in g["espelho"]["dias"] if x["data"] == dia)
        # batidas reais do mesmo minuto (trava contornada no teste) contam; o ajuste aprovado com a mesma hora não soma mais uma
        n_real = DB.ponto_batidas.count_documents({"func_id": FID, "data": dia, "hora": hora, "anulada": {"$ne": True}})
        assert d["batidas"].count(hora) == n_real, (d, n_real)


class TestRpaEmail:
    def test_rpa_email_link_absoluto(self):
        r = requests.post(f"{API}/folha/empresas/{EID}/rpa", headers=OWNER, json={"nome": "TEST_Email 408", "cpf": "11144477735", "servico": "Teste e-mail",
                                                                                  "valor": 300, "data": HOJE.isoformat(), "email": "delivered@resend.dev",
                                                                                  "to": "x@evil.com", "html": "<b>x</b>", "subject": "hack"})
        assert r.status_code == 200, r.text
        rid = r.json()["rpa_id"]
        b = requests.post(f"{API}/folha/empresas/{EID}/rpa/{rid}/baixa", headers=OWNER)
        assert b.status_code == 200 and b.json()["recibo_enviado"] is True, b.text
        doc = DB.rpas.find_one({"rpa_id": rid})
        assert doc.get("email") == "delivered@resend.dev"
        assert requests.get(f"{API}/rpa/recibo/{doc['token']}").content[:4] == b"%PDF"
        # sem auth -> 401
        assert requests.post(f"{API}/folha/empresas/{EID}/rpa/{rid}/baixa").status_code in (401, 403)
