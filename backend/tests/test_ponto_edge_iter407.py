# Iter407 edge: RPA e-mail do recibo (delivered@resend.dev) + link público; ajuste com data inexistente.
import json
import os

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
API = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
EID, FID = "TEST_ponto_emp", "TEST_ponto_f1"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
S = json.load(open("/tmp/iter336.json"))
OWNER = {"Authorization": f"Bearer {S['owner']['token']}"}


class TestEdge:
    def test_rpa_email_recibo(self):
        r = requests.post(f"{API}/folha/empresas/{EID}/rpa", headers=OWNER, json={"nome": "TEST_Email Auto", "cpf": "11144477735", "servico": "Teste e-mail",
                                                                                  "valor": 500, "data": "2026-12-10", "email": "delivered@resend.dev",
                                                                                  "to": "x@evil.com", "html": "<b>x</b>", "subject": "hack"})
        assert r.status_code == 200, r.text
        rid = r.json()["rpa_id"]
        b = requests.post(f"{API}/folha/empresas/{EID}/rpa/{rid}/baixa", headers=OWNER)
        print("BAIXA", b.status_code, b.text)
        assert b.status_code == 200 and b.json()["recibo_enviado"] is True
        tok = DB.rpas.find_one({"rpa_id": rid})["token"]
        p = requests.get(f"{API}/rpa/recibo/{tok}")
        assert p.status_code == 200 and p.content[:4] == b"%PDF"
        assert requests.get(f"{API}/rpa/recibo/{'x' * 32}").status_code == 404

    def test_ajuste_data_inexistente(self):
        r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"})
        ft = {"Authorization": f"Bearer {r.json()['session_token']}"}
        r = requests.post(f"{API}/folha/empresas/{EID}/ponto/{FID}/dias/2026-11-31", headers=OWNER, json={"decisao": "justificar", "motivo": "TEST_data invalida"})  # iter410: ajuste do funcionário removido
        print("JUSTIFICAR 2026-11-31", r.status_code, r.text[:200])
        r2 = requests.post(f"{API}/folha/empresas/{EID}/ponto/{FID}/abonar", headers=OWNER, json={"data": "2020-01-01", "hora": None, "motivo": "TEST_antigo"})
        print("ABONAR 2020", r2.status_code)
        assert r.status_code in (400, 422)
