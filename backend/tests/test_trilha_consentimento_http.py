# Trilha por caso (HTTP público): consentimento CS-04, protocolo CS-05, salvar progresso
import os
import uuid

import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
S = "isencao-ir-e-restituicao-doenca-grave"
URL = f"{BASE_URL}/api/casos/meu-caso/servicos/{S}"
TERMO = "consentimento_dados_sensiveis_v1_2026-12-16"


@pytest.fixture(scope="module")
def s():
    r = requests.post(f"{BASE_URL}/api/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=20)
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code} {r.text[:200]}")
    tok = r.json().get("token") or r.json().get("session_token") or r.json().get("access_token")
    ses = requests.Session()
    ses.headers.update({"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    # limpeza: apaga só o registro de trilha criado por este teste (se não existia antes)
    from pymongo import MongoClient
    load_dotenv('/app/backend/.env')
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    uid = r.json().get("user", {}).get("user_id")
    filtro = {"chave": f"u:{uid}", "caso_id": "meu-caso", "codigo": S}
    existia = db.casos_trilhas.find_one(filtro, {"_id": 1})
    yield ses
    if not existia and uid:
        novo = db.casos_trilhas.find_one(filtro, {"_id": 1})
        if novo:
            db.casos_trilhas.delete_one({"_id": novo["_id"]})


def _k():
    return f"TEST_{uuid.uuid4().hex[:10]}"


def test_sem_auth_401():
    r = requests.post(f"{URL}/avancar", json={"concluir": True}, timeout=20)
    assert r.status_code in (401, 403)


@pytest.mark.parametrize("dados", [{}, {"consentimento_dados_sensiveis": ""}, {"consentimento_dados_sensiveis": "x"},
                                    {"consentimento_dados_sensiveis": "sim"}, {"consentimento_dados_sensiveis": True},
                                    {"consentimento_dados_sensiveis": TERMO + " "}])
def test_concluir_sem_termo_valido_409(s, dados):
    r = s.post(f"{URL}/avancar", json={"dados_informados": dados, "rascunho_pronto": True, "conferencia_concluida": True, "concluir": True, "idempotency_key": _k()}, timeout=20)
    assert r.status_code == 409, r.text
    assert r.json()["detail"]["codigo"] == "CS-04"


def test_concluir_sem_conferencia_cs03(s):
    r = s.post(f"{URL}/avancar", json={"dados_informados": {"consentimento_dados_sensiveis": TERMO}, "concluir": True, "idempotency_key": _k()}, timeout=20)
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "CS-03"


def test_salvar_progresso_200(s):
    r = s.post(f"{URL}/avancar", json={"dados_informados": {"nome_doenca": "TEST_x"}, "rascunho_pronto": True, "idempotency_key": _k()}, timeout=20)
    assert r.status_code == 200, r.text
    assert r.json()["etapa_atual"] in ("meio", "fim")
    g = s.get(f"{URL}/trilha", timeout=20).json()
    assert g["dados_informados"].get("nome_doenca") == "TEST_x"


def test_concluir_com_termo_200(s):
    r = s.post(f"{URL}/avancar", json={"dados_informados": {"consentimento_dados_sensiveis": TERMO}, "rascunho_pronto": True, "conferencia_concluida": True, "concluir": True, "idempotency_key": _k()}, timeout=20)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["concluido"] is True and j["etapa_atual"] == "fim"


def test_protocolo_cs05(s):
    r = s.post(f"{URL}/acoes", json={"finalidade": "pedido", "dados_informados": {}, "idempotency_key": _k()}, timeout=20)
    assert r.status_code == 409
    d = r.json()["detail"]
    assert d["codigo"] == "CS-05" and "Nenhum protocolo" in d["texto"] and "Meu INSS" in d["texto"]
