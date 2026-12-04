"""Iteration 114: WhatsApp code 409 JSON, gov-credentials 410, /servicos/{slug}/pedido (admin isento, client sem CPF 422, gratuito), govbr steps config, quiz result without dates/values."""
import os
import re
import uuid

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", ".env"))
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
RUN = uuid.uuid4().hex[:6]
ADMIN = ("equipe@inssfacil.com", "EquipeINSS2026")
CREATED = {"users": [], "pedidos": [], "quizzes": []}
RX = re.compile(r"\b(19|20)\d{2}\b|R\$|\b(janeiro|fevereiro|março|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)\b", re.I)


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {email}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}", "X-Superficie": "site"}


@pytest.fixture(scope="module")
def client():
    email = f"test_it114_{RUN}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "Teste123!", "name": "TEST It114", "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    CREATED["users"].append(r.json()["user"]["user_id"])
    return {"Authorization": f"Bearer {r.json()['session_token']}", "X-Superficie": "site"}


@pytest.fixture(scope="module", autouse=True)
def _cleanup():
    yield
    for p in CREATED["pedidos"]:
        DB.servico_pedidos.delete_one({"pedido_id": p})
    for q in CREATED["quizzes"]:
        DB.quizzes.delete_one({"quiz_id": q})
    for uid in CREATED["users"]:
        for c in ("quizzes", "triages", "servico_pedidos", "documents"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


# --- acesso por código via WhatsApp ---
def test_whatsapp_409_json():
    r = requests.post(f"{BASE}/auth/codigo/solicitar", json={"contato": "11987650000", "dispositivo": f"dev-it114-{RUN}"}, timeout=30)
    assert r.status_code == 409, r.text[:200]
    assert r.json().get("estado") == "falha_no_envio" or r.json().get("detail", {}).get("estado") == "falha_no_envio", r.text


# --- gov.br senha descontinuada ---
def test_gov_credentials_410(client):
    r = requests.post(f"{BASE}/gov-credentials", json={"login": "52998224725", "password": "x", "has_2fa": False, "consent": True}, headers=client, timeout=30)
    assert r.status_code == 410, r.text


def test_config_govbr_steps_have_cnis():
    r = requests.get(f"{BASE}/config", timeout=30)
    assert r.status_code == 200
    titles = [s.get("title") for s in r.json().get("govbr_steps") or []]
    print("govbr_steps:", titles)
    assert any("Emita o seu CNIS" in (t or "") for t in titles)


# --- catálogo + pedido de serviço ---
def _itens(h):
    r = requests.get(f"{BASE}/catalogo?perfil=consumidor", headers=h, timeout=30)
    assert r.status_code == 200
    return r.json()["itens"]


def test_catalogo_precos(client):
    itens = _itens(client)
    print([(i["slug"], i.get("modelo"), i.get("preco_centavos"), i.get("preco_mensal_centavos")) for i in itens])
    assert any(i["slug"] == "diagnostico-caso" for i in itens)
    assert any((i.get("preco_centavos") or i.get("preco_mensal_centavos")) for i in itens)


def test_admin_pedido_isento():
    h = login(*ADMIN)
    paid = next(i for i in _itens(h) if i.get("preco_centavos"))
    r = requests.post(f"{BASE}/servicos/{paid['slug']}/pedido", json={"forma": "PIX"}, headers=h, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED["pedidos"].append(d["pedido_id"])
    assert d["status"] == "pago" and d["isento"] is True and "_id" not in d


def test_client_sem_cpf_422(client):
    paid = next(i for i in _itens(client) if i.get("preco_centavos"))
    r = requests.post(f"{BASE}/servicos/{paid['slug']}/pedido", json={"forma": "BOLETO"}, headers=client, timeout=30)
    assert r.status_code == 422 and "cpf_obrigatorio" in r.text, r.text


def test_pedido_slug_inexistente_e_forma_invalida(client):
    assert requests.post(f"{BASE}/servicos/nao-existe/pedido", json={"forma": "PIX"}, headers=client, timeout=30).status_code == 404
    assert requests.post(f"{BASE}/servicos/diagnostico-caso/pedido", json={"forma": "DINHEIRO"}, headers=client, timeout=30).status_code == 422


def test_pedido_gratuito_pago(client):
    r = requests.post(f"{BASE}/servicos/diagnostico-caso/pedido", json={"forma": "PIX"}, headers=client, timeout=30)
    assert r.status_code == 200, r.text
    CREATED["pedidos"].append(r.json()["pedido_id"])
    assert r.json()["status"] == "pago" and r.json()["isento"] is False


# --- análise gratuita sem datas/valores ---
def test_quiz_result_sem_datas(client):
    r = requests.post(f"{BASE}/ai/quiz/start", json={"nascimento": "10/05/1958", "sexo": "M", "recebe_beneficio": False, "pedido_negado": False}, headers=client, timeout=120)
    assert r.status_code == 200, r.text
    qid = r.json()["quiz_id"]
    CREATED["quizzes"].append(qid)
    step = r.json()["step"]
    for _ in range(14):
        if step.get("tipo") == "resultado":
            break
        ans = "pular_foto" if step.get("tipo") in ("foto", "documento") else ("sim" if step.get("tipo") != "deficiencia" else "nenhuma")
        rr = requests.post(f"{BASE}/ai/quiz/{qid}/answer", json={"answer": ans if step.get("tipo") != "deficiencia" else "nao"}, headers=client, timeout=120)
        assert rr.status_code == 200, rr.text
        step = rr.json()["step"]
    print("RESULT:", {k: step.get(k) for k in ("benefit_name", "explicacao", "regras_cumpridas", "proximos_passos", "atrasados")})
    assert step.get("tipo") == "resultado"
    assert "valor_estimado" not in step and "data_requisitos" not in step
    assert not RX.search(step.get("explicacao") or ""), step.get("explicacao")
    leaks = [x for x in (step.get("regras_cumpridas") or []) + (step.get("proximos_passos") or []) if RX.search(str(x))]
    print("Other-field leaks:", leaks)
