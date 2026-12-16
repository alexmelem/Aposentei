"""Iter315: POST /api/motores/{slug}/sugerir — formato '7.500,00', data_ciencia sem barras, caso_id do espaço (salários do cliente), caso de outro espaço 404."""
import os
import uuid

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
AUTO = f"{BASE}/motores/mapa-auto-infracao/sugerir"
REQ = f"{BASE}/motores/requerimento-beneficio/sugerir"


def _n(s):
    return float(s.replace(".", "").replace(",", "."))


@pytest.fixture(scope="module")
def owner():
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    tok = r.json().get("token") or r.json().get("session_token")
    if not tok:
        pytest.skip(f"login dono falhou {r.status_code}")
    s.headers["Authorization"] = f"Bearer {tok}"
    return s


@pytest.fixture(scope="module")
def casos(owner):
    """Caso TEST_ no espaço do dono (com salários próprios) e caso TEST_ de outro espaço; apagados por id no fim."""
    u = db.users.find_one({"email": "test_owner_desat@exemplo.com"}, {"_id": 0, "user_id": 1})
    m = db.office_members.find_one({"user_id": u["user_id"], "status": "ativo"}, {"_id": 0, "office_id": 1})
    if not m:
        pytest.skip("dono sem espaço")
    meu, outro = f"TEST_c315_{uuid.uuid4().hex[:8]}", f"TEST_c315x_{uuid.uuid4().hex[:8]}"
    db.office_cases.insert_one({"case_id": meu, "office_id": m["office_id"], "title": "TEST_ iter315", "client_id": "TEST_cli315"})
    db.office_cases.insert_one({"case_id": outro, "office_id": "of_TEST_outro315", "title": "TEST_ iter315 outro", "client_id": "TEST_cli315x"})
    yield {"meu": meu, "outro": outro, "office_id": m["office_id"]}
    db.office_cases.delete_many({"case_id": {"$in": [meu, outro]}})
    db.casos_salarios.delete_many({"caso_id": {"$in": [meu, outro]}})
    db.casos_periodos.delete_many({"caso_id": {"$in": [meu, outro]}})


# --- formato e data sem barras (auto de infração)
class TestAutoFormato:
    def test_formato_7500(self, owner):
        d = owner.post(AUTO, json={"dados": {"valor_principal": "10000", "tipo_multa": "oficio", "competencia_final": "03/2024", "data_ciencia": "10/12/2026"}}, timeout=40).json()
        print(d)
        assert d["valores"]["multa"] == "7.500,00"
        assert "," in d["valores"]["juros"] and len(d["valores"]["juros"].split(",")[1]) == 2

    def test_data_sem_barras(self, owner):
        a = owner.post(AUTO, json={"dados": {"valor_principal": "10000", "competencia_final": "03/2024", "data_ciencia": "10/12/2026"}}, timeout=40).json()
        b = owner.post(AUTO, json={"dados": {"valor_principal": "10000", "competencia_final": "03/2024", "data_ciencia": "10122026"}}, timeout=40).json()
        assert "juros" in b["valores"] and b["valores"]["juros"] == a["valores"]["juros"]

    def test_ciencia_antes_vencimento_sem_juros(self, owner):
        d = owner.post(AUTO, json={"dados": {"valor_principal": "10000", "competencia_final": "03/2024", "data_ciencia": "15/03/2024"}}, timeout=40).json()
        assert "juros" not in d["valores"] and d["valores"]["multa"] == "7.500,00"

    def test_isolada_sem_multa(self, owner):
        d = owner.post(AUTO, json={"dados": {"valor_principal": "10000", "tipo_multa": "isolada", "competencia_final": "03/2024", "data_ciencia": "10/12/2026"}}, timeout=40).json()
        assert "multa" not in d["valores"]


# --- caso_id no espaço: médias do caso do cliente, nunca do profissional
class TestCasoEspaco:
    def test_medias_do_caso_do_cliente(self, owner, casos):
        itens = [{"sid": "a1", "competencia": "01/2025", "valor": 4321, "empresa": "TEST_Cli"},
                 {"sid": "a2", "competencia": "02/2025", "valor": 4321, "empresa": "TEST_Cli"}]
        r = owner.put(f"{BASE}/casos/{casos['meu']}/salarios", json={"itens": itens, "regra": "ec103"}, timeout=30)
        assert r.status_code == 200, r.text
        d = owner.post(REQ, json={"dados": {}, "caso_id": casos["meu"]}, timeout=40).json()
        print(d)
        assert d["valores"].get("media_atual") == "4.321,00"
        meu = owner.post(REQ, json={"dados": {}, "caso_id": "meu-caso"}, timeout=40).json()
        assert meu["valores"].get("media_atual") != "4.321,00"

    def test_sem_caso_nao_preenche_medias(self, owner):
        d = owner.post(REQ, json={"dados": {}, "caso_id": ""}, timeout=40)
        assert d.status_code == 200
        assert "media_atual" not in d.json()["valores"] and "media_80" not in d.json()["valores"]

    def test_caso_de_outro_espaco_404(self, owner, casos):
        r = owner.post(REQ, json={"dados": {}, "caso_id": casos["outro"]}, timeout=40)
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "CS-01"

    def test_caso_inexistente_404(self, owner):
        assert owner.post(REQ, json={"dados": {}, "caso_id": "TEST_nao_existe"}, timeout=40).status_code == 404
