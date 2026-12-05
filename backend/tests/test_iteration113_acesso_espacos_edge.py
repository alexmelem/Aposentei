"""Iteration 113: edge checks via PUBLIC URL for acesso por código, billing orders (PIX), quiz start profile, documents analyze 'problema', convites."""
import os
import time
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
CREATED = {"users": [], "offices": [], "orders": [], "quizzes": []}


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {email}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}", "X-Superficie": "site"}


@pytest.fixture(scope="module")
def test_user():
    email = f"test_it113_{RUN}@example.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": email, "password": "Teste123!", "name": "TEST It113", "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    uid = r.json()["user"]["user_id"]
    CREATED["users"].append(uid)
    return {"Authorization": f"Bearer {r.json()['session_token']}", "X-Superficie": "site"}, uid


@pytest.fixture(scope="module", autouse=True)
def _cleanup():
    adm = DB.users.find_one({"email": ADMIN[0]}, {"_id": 0, "espaco_ativo": 1, "user_id": 1}) or {}
    yield
    if adm.get("user_id"):
        DB.users.update_one({"user_id": adm["user_id"]}, {"$set": {"espaco_ativo": adm.get("espaco_ativo")}})
    for oid in CREATED["offices"]:
        for c in ("office_members", "credit_grants", "subscriptions", "billing_orders", "invoice_lines", "consumos"):
            DB[c].delete_many({"office_id": oid})
        DB.offices.delete_one({"office_id": oid})
    for q in CREATED["quizzes"]:
        DB.quizzes.delete_one({"quiz_id": q})
    for uid in CREATED["users"]:
        DB.quizzes.delete_many({"user_id": uid})
        DB.documents.delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


# --- acesso por código ---
@pytest.mark.skip(reason="superado: /api/auth/codigo/* saiu na entrada única CPF + PIN (dez/2026); coberto por test_iter137_cpf_pin_conta")
class TestCodigo:
    def test_contato_invalido(self):
        t0 = time.monotonic()
        r = requests.post(f"{BASE}/auth/codigo/solicitar", json={"contato": "joao@", "dispositivo": f"dev-it113-{RUN}"}, timeout=30)
        assert r.status_code == 400
        assert r.json().get("estado") == "contato_invalido"
        assert time.monotonic() - t0 >= 1.2

    def test_whatsapp_falha_no_envio_tempo_igual(self):
        tempos = []
        for num in ("(91) 90000-0001", "(91) 90000-0002"):
            t0 = time.monotonic()
            r = requests.post(f"{BASE}/auth/codigo/solicitar", json={"contato": num, "dispositivo": f"dev-it113-{RUN}"}, timeout=30)
            tempos.append(time.monotonic() - t0)
            assert r.status_code in (409, 429), r.text
            # NOTE: ingress/Cloudflare replaces 502 bodies with an HTML page, so JSON estado is lost on public URL
            if r.status_code == 409 and "json" not in r.headers.get("content-type", ""):
                print("502 body replaced by ingress HTML (estado lost)")
                body = ""
            else:
                assert r.json().get("estado") in ("falha_no_envio", "reenvio_bloqueado")
                body = str(r.json()).lower()
            assert "não cadastrado" not in body and "não encontrado" not in body
        assert min(tempos) >= 1.2
        assert abs(tempos[0] - tempos[1]) < 0.8, tempos


# --- billing orders ---
class TestBilling:
    def test_admin_order_isento(self):
        h = login(*ADMIN)
        r = requests.post(f"{BASE}/espacos", json={"catalogo": "empresa", "nome": f"TEST_Admin {RUN}", "cnpj": "11222333000181"}, headers=h, timeout=30)
        assert r.status_code == 200, r.text
        oid = r.json()["office_id"]
        if not r.json().get("existente"):
            CREATED["offices"].append(oid)
        requests.post(f"{BASE}/espacos/ativo", json={"office_id": oid}, headers=h, timeout=30)
        r = requests.post(f"{BASE}/office/billing/orders", json={"plano": "escritorio", "forma": "PIX"}, headers=h, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d.get("isento") is True and d.get("status") == "pago" and d.get("total") == 0
        assert d.get("forma") == "PIX"

    def test_owner_order_forma(self, test_user):
        h, uid = test_user
        r = requests.post(f"{BASE}/espacos", json={"catalogo": "empresa", "nome": f"TEST_Emp {RUN}", "cnpj": "11222333000181"}, headers=h, timeout=30)
        assert r.status_code == 200, r.text
        CREATED["offices"].append(r.json()["office_id"])
        r = requests.post(f"{BASE}/office/billing/orders", json={"plano": "escritorio", "forma": "BOLETO"}, headers=h, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["forma"] == "BOLETO" and d["status"] == "aguardando_pagamento" and d["total"] > 0 and not d.get("isento")

    def test_order_forma_invalida(self, test_user):
        h, _ = test_user
        r = requests.post(f"{BASE}/office/billing/orders", json={"plano": "escritorio", "forma": "BITCOIN"}, headers=h, timeout=30)
        assert r.status_code == 422

    def test_superficie_app_recusada(self, test_user):
        h, _ = test_user
        r = requests.get(f"{BASE}/espaco/servicos", headers={**h, "X-Superficie": "app"}, timeout=30)
        assert r.status_code in (403, 409), r.status_code

    def test_convite_valido_e_invalido(self, test_user):
        h, _ = test_user
        r = requests.get(f"{BASE}/convites/tokeninvalido_tokeninvalido_123", timeout=30)
        d = r.json()
        assert d["estado"] == "invalido" and d["codigo"] == "TR-06" and "escritorio" not in d
        r = requests.post(f"{BASE}/office/invites", json={"email": f"test_conv_{RUN}@example.com", "role": "apoio"}, headers=h, timeout=30)
        assert r.status_code == 200, r.text
        tok = r.json()["invite_token"]
        d = requests.get(f"{BASE}/convites/{tok}", timeout=30).json()
        assert d["estado"] == "valido" and d["escritorio"] == f"TEST_Emp {RUN}"
        assert d["limite"] == "Fatura e cobrança ficam com o administrador." and d["papel"] == "Assistente" and d["valido_ate"]


# --- quiz start profile ---
class TestQuiz:
    def test_quiz_start_profile(self, test_user):
        h, uid = test_user
        r = requests.post(f"{BASE}/ai/quiz/start", json={"nascimento": "10/05/1965", "sexo": "F", "recebe_beneficio": False, "pedido_negado": True}, headers=h, timeout=90)
        assert r.status_code == 200, r.text
        qid = r.json()["quiz_id"]
        CREATED["quizzes"].append(qid)
        assert r.json()["step"]
        q = DB.quizzes.find_one({"quiz_id": qid})
        assert len(q["history"]) == 4
        u = DB.users.find_one({"user_id": uid})
        assert u.get("birth_date") == "10/05/1965" and u.get("sexo") == "F"

    def test_quiz_start_sem_corpo(self, test_user):
        h, _ = test_user
        r = requests.post(f"{BASE}/ai/quiz/start", headers=h, timeout=90)
        assert r.status_code == 200, r.text
        CREATED["quizzes"].append(r.json()["quiz_id"])
        assert len(DB.quizzes.find_one({"quiz_id": r.json()["quiz_id"]})["history"]) == 0


# --- documents analyze problema ---
class TestDocAnalyze:
    def test_analyze_problema_key(self, test_user):
        h, _ = test_user
        h2 = {"Authorization": h["Authorization"]}
        import io
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (600, 400), "white")
        ImageDraw.Draw(img).text((20, 20), "LISTA DE COMPRAS: arroz, feijao, cafe", fill="black")
        buf = io.BytesIO(); img.save(buf, "PNG")
        files = {"file": ("TEST_doc.png", buf.getvalue(), "image/png")}
        r = requests.post(f"{BASE}/upload", files=files, data={"kind": "cnis"}, headers=h2, timeout=60)
        if r.status_code not in (200, 201):
            pytest.skip(f"upload failed {r.status_code}: {r.text[:200]}")
        did = r.json().get("doc_id")
        r = requests.post(f"{BASE}/documents/{did}/analyze", headers=h2, timeout=120)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "problema" in d
        if d["problema"] is not None:
            assert {"tipo", "titulo", "texto", "dica"} <= set(d["problema"].keys())
