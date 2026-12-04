# Iteração 117: análise preliminar sem cadastro (visitante), resgate após login, catálogo público e limite por IP
import hashlib
import os
import secrets
import uuid
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("EXPO_BACKEND_URL", os.environ.get("EXPO_PUBLIC_BACKEND_URL", "")).rstrip("/")
if not BASE_URL:
    for line in open("/app/frontend/.env"):
        if line.startswith("EXPO_PUBLIC_BACKEND_URL=") or line.startswith("EXPO_BACKEND_URL="):
            BASE_URL = line.split("=", 1)[1].strip().strip('"').rstrip("/")
API = f"{BASE_URL}/api"


def _env(k):
    for line in open("/app/backend/.env"):
        if line.startswith(k + "="):
            return line.split("=", 1)[1].strip().strip('"')


db = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]
CREATED_QUIZZES, CREATED_TRIAGES = [], []


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for qid in CREATED_QUIZZES:
        db.quizzes.delete_one({"quiz_id": qid})
    for tid in CREATED_TRIAGES:
        db.triages.delete_one({"triage_id": tid})


@pytest.fixture(scope="module")
def token():
    r = requests.post(f"{API}/auth/login", json={"email": "teste@inssfacil.com", "password": "teste123"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code}")
    return r.json()["session_token"]


def _plant_guest(current, ip="TEST_ip", chave=None):
    chave = chave or secrets.token_urlsafe(24)
    qid = f"qz_test{uuid.uuid4().hex[:8]}"
    db.quizzes.insert_one({"quiz_id": qid, "user_id": None, "guest_hash": hashlib.sha256(chave.encode()).hexdigest(), "guest_ip": ip,
                           "dados": {}, "history": [{"q": "Sexo", "a": "feminino"}], "current": current,
                           "created_at": datetime.now(timezone.utc)})
    CREATED_QUIZZES.append(qid)
    return qid, chave


RESULT = {"tipo": "resultado", "benefit_key": "auxilio_doenca", "benefit_name": "TEST_BPC", "explicacao": "TEST explicação", "documentos": [], "proximos_passos": []}
GUEST = {}


# Catálogo público
def test_catalogo_sem_login():
    r = requests.get(f"{API}/catalogo?perfil=consumidor", timeout=30)
    assert r.status_code == 200
    d = r.json()
    assert d["perfil"] == "consumidor" and isinstance(d["itens"], list) and len(d["itens"]) > 0
    assert any(i.get("slug") == "relatorio-caso" for i in d["itens"])


# Visitante: start
def test_guest_start():
    r = requests.post(f"{API}/ai/quiz/start", json={"sexo": "F", "nascimento": "10/05/1960"}, timeout=90)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["quiz_id"].startswith("qz_") and d.get("chave") and isinstance(d["step"], dict)
    assert d["step"].get("tipo") != "resultado"
    CREATED_QUIZZES.append(d["quiz_id"])
    GUEST.update(d)
    doc = db.quizzes.find_one({"quiz_id": d["quiz_id"]})
    assert doc["user_id"] is None and doc["guest_hash"] == hashlib.sha256(d["chave"].encode()).hexdigest()
    GUEST["ip"] = doc["guest_ip"]


def test_guest_answer_wrong_or_missing_chave_404():
    qid = GUEST["quiz_id"]
    assert requests.post(f"{API}/ai/quiz/{qid}/answer", json={"answer": "nao", "chave": "errada"}, timeout=30).status_code == 404
    assert requests.post(f"{API}/ai/quiz/{qid}/answer", json={"answer": "nao"}, timeout=30).status_code == 404


def test_guest_answer_foto_401():
    r = requests.post(f"{API}/ai/quiz/{GUEST['quiz_id']}/answer", json={"answer": "foto", "chave": GUEST["chave"]}, timeout=30)
    assert r.status_code == 401


def test_guest_answer_ok():
    r = requests.post(f"{API}/ai/quiz/{GUEST['quiz_id']}/answer", json={"answer": "nao", "chave": GUEST["chave"]}, timeout=90)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["count"] >= 1 and d["step"].get("tipo") != "resultado"


def test_guest_other_user_cannot_answer_guest_quiz(token):
    # usuário logado não acessa quiz de visitante via /answer
    r = requests.post(f"{API}/ai/quiz/{GUEST['quiz_id']}/answer", json={"answer": "nao", "chave": GUEST["chave"]},
                      headers={"Authorization": f"Bearer {token}"}, timeout=30)
    assert r.status_code == 404


# Visitante nunca recebe o resultado
def test_guest_result_blocked():
    qid, chave = _plant_guest(dict(RESULT))
    r = requests.post(f"{API}/ai/quiz/{qid}/answer", json={"answer": "sim", "chave": chave}, timeout=30)
    assert r.status_code == 200
    st = r.json()["step"]
    assert st["tipo"] == "resultado_bloqueado" and "benefit_key" not in st and "explicacao" not in st
    GUEST["res_qid"], GUEST["res_chave"] = qid, chave


# Resgate após login
def test_resgatar_sem_login_401():
    r = requests.post(f"{API}/ai/quiz/{GUEST['res_qid']}/resgatar", json={"answer": "resgatar", "chave": GUEST["res_chave"]}, timeout=30)
    assert r.status_code == 401


def test_resgatar_sem_chave_400(token):
    r = requests.post(f"{API}/ai/quiz/{GUEST['res_qid']}/resgatar", json={"answer": "resgatar"}, headers={"Authorization": f"Bearer {token}"}, timeout=30)
    assert r.status_code == 400


def test_resgatar_chave_errada_404(token):
    r = requests.post(f"{API}/ai/quiz/{GUEST['res_qid']}/resgatar", json={"answer": "resgatar", "chave": "x"}, headers={"Authorization": f"Bearer {token}"}, timeout=30)
    assert r.status_code == 404


def test_resgatar_ok_e_segunda_vez_404(token):
    h = {"Authorization": f"Bearer {token}"}
    qid = GUEST["res_qid"]
    r = requests.post(f"{API}/ai/quiz/{qid}/resgatar", json={"answer": "resgatar", "chave": GUEST["res_chave"]}, headers=h, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["step"]["tipo"] == "resultado" and d["step"]["benefit_name"] == "TEST_BPC"
    doc = db.quizzes.find_one({"quiz_id": qid})
    assert doc["user_id"] and doc["guest_hash"] is None
    tri = db.triages.find_one({"answers.quiz_id": qid})
    assert tri is not None
    CREATED_TRIAGES.append(tri["triage_id"])
    assert tri["user_id"] == doc["user_id"] and tri["recommended_benefit"] == "auxilio_doenca"
    r2 = requests.post(f"{API}/ai/quiz/{qid}/resgatar", json={"answer": "resgatar", "chave": GUEST["res_chave"]}, headers=h, timeout=30)
    assert r2.status_code == 404
    # agora dono pode reabrir via /answer logado e vê o resultado real
    r3 = requests.post(f"{API}/ai/quiz/{qid}/answer", json={"answer": "sim"}, headers=h, timeout=30)
    assert r3.status_code == 200 and r3.json()["step"]["tipo"] == "resultado"


def test_resgatar_meio_do_quiz(token):
    # quiz ainda em pergunta: vincula e devolve a pergunta, sem gravar triage
    qid, chave = _plant_guest({"tipo": "pergunta", "texto": "TEST pergunta?"})
    r = requests.post(f"{API}/ai/quiz/{qid}/resgatar", json={"answer": "resgatar", "chave": chave}, headers={"Authorization": f"Bearer {token}"}, timeout=30)
    assert r.status_code == 200 and r.json()["step"]["tipo"] == "pergunta"
    assert db.triages.find_one({"answers.quiz_id": qid}) is None


# Usuário logado continua igual
def test_logged_start_and_answer(token):
    h = {"Authorization": f"Bearer {token}"}
    r = requests.post(f"{API}/ai/quiz/start", json={}, headers=h, timeout=90)
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED_QUIZZES.append(d["quiz_id"])
    assert "chave" not in d
    doc = db.quizzes.find_one({"quiz_id": d["quiz_id"]})
    assert doc["user_id"] and doc.get("guest_hash") is None
    r2 = requests.post(f"{API}/ai/quiz/{d['quiz_id']}/answer", json={"answer": "nao"}, headers=h, timeout=90)
    assert r2.status_code == 200 and r2.json()["count"] == 1


# Iteração 118: X-Forwarded-For inventado (primeiro endereço) não muda o IP registrado
def test_guest_xff_spoof_ignored():
    r = requests.post(f"{API}/ai/quiz/start", json={}, headers={"X-Forwarded-For": "9.9.9.9"}, timeout=90)
    assert r.status_code == 200, r.text
    qid = r.json()["quiz_id"]
    CREATED_QUIZZES.append(qid)
    doc = db.quizzes.find_one({"quiz_id": qid})
    assert doc["guest_ip"] != "9.9.9.9"
    if GUEST.get("ip"):
        assert doc["guest_ip"] == GUEST["ip"]


# Limite de 15 análises/hora por IP (planta 15 quizzes com o IP visto pelo backend)
def test_guest_rate_limit_429():
    ip = GUEST.get("ip")
    if not ip:
        pytest.skip("ip do visitante desconhecido")
    existing = db.quizzes.count_documents({"guest_ip": ip, "created_at": {"$gt": datetime.now(timezone.utc).replace(microsecond=0) - __import__("datetime").timedelta(hours=1)}})
    for _ in range(max(0, 15 - existing)):
        _plant_guest({"tipo": "pergunta", "texto": "TEST"}, ip=ip)
    r = requests.post(f"{API}/ai/quiz/start", json={}, timeout=30)
    assert r.status_code == 429
    assert r.json().get("detail") == "muitas_analises"
    # o cabeçalho inventado também não burla o limite
    r2 = requests.post(f"{API}/ai/quiz/start", json={}, headers={"X-Forwarded-For": "9.9.9.9"}, timeout=30)
    assert r2.status_code == 429


# Tempo conferido: sem sexo não compara regra de transição; aposentadoria especial não aparece (unitário, extrai a função do server.py)
def _load_tempo_conferido():
    import ast
    from typing import Optional
    src = open("/app/backend/server.py").read()
    node = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "_tempo_conferido")
    ns = {"Optional": Optional}
    exec(compile(ast.Module(body=[node], type_ignores=[]), "server.py", "exec"), ns)
    return ns["_tempo_conferido"]


SAIDA = {"motor": "v1", "base": "b1", "resultados": [{"regra": {"id": "CF-01"}, "estado": "comprovado", "valores": {"anos": 31, "meses": 2, "dias": 3}},
                                                        {"regra": {"id": "CF-02"}, "estado": "comprovado", "valores": {"total": 370}}]}


@pytest.mark.parametrize("sexo,esperadas", [(None, 1), ("F", 2), ("M", 2)])
def test_tempo_conferido_regras(sexo, esperadas):
    f = _load_tempo_conferido()
    out = f(SAIDA, sexo)
    nomes = [c["regra"] for c in out["comparacao"]]
    assert len(nomes) == esperadas
    assert not any("especial" in n.lower() for n in nomes)
    if sexo is None:
        assert not any("transição" in n for n in nomes)
    if sexo == "F":
        assert out["comparacao"][1]["situacao"] == "atinge"
    if sexo == "M":
        assert out["comparacao"][1]["situacao"] == "nao_atinge"
