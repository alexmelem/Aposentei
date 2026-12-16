"""Iter312: GET /api/indices/sugestao (alíquota + Selic pela data do evento) e POST /api/office/assinaturas sem plano (402 antes do Autentique) + papel apoio (403 AS-05)."""
import json
import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
OFFICE = "of_a9afc3c07a08"


@pytest.fixture(scope="module")
def cli():
    s = requests.Session()
    r = s.post(f"{BASE}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    if r.status_code != 200:
        r = s.post(f"{BASE}/auth/login", json={"email": "teste@inssfacil.com", "password": "teste123"}, timeout=30)
    tok = r.json().get("token") or r.json().get("session_token")
    if not tok:
        pytest.skip(f"login falhou {r.status_code}")
    s.headers["Authorization"] = f"Bearer {tok}"
    return s


@pytest.fixture(scope="module")
def owner():
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    tok = r.json().get("token") or r.json().get("session_token")
    if not tok:
        pytest.skip(f"login dono falhou {r.status_code}")
    s.headers["Authorization"] = f"Bearer {tok}"
    return s


# --- indices/sugestao
class TestIndices:
    def test_2024_evento_dez2026(self, cli):
        r = cli.get(f"{BASE}/indices/sugestao", params={"competencia": "03/2024", "evento": "2026-12-10"}, timeout=40)
        assert r.status_code == 200, r.text
        d = r.json()
        print(json.dumps(d, ensure_ascii=False))
        assert d["aliquota_pct"] == 14
        assert d["selic_pct"] is not None and 28 <= d["selic_pct"] <= 38
        assert d["evento"] == "2026-12-10"
        assert "4390" in d["fontes"]["selic"]

    def test_2010(self, cli):
        r = cli.get(f"{BASE}/indices/sugestao", params={"competencia": "03/2010", "evento": "2026-12-10"}, timeout=40)
        d = r.json()
        print(json.dumps(d, ensure_ascii=False))
        assert r.status_code == 200 and d["aliquota_pct"] == 11 and d["selic_pct"] and d["selic_pct"] > 100

    def test_evento_muda_selic(self, cli):
        a = cli.get(f"{BASE}/indices/sugestao", params={"competencia": "03/2024", "evento": "2026-12-10"}, timeout=40).json()
        b = cli.get(f"{BASE}/indices/sugestao", params={"competencia": "03/2024", "evento": "2025-06-15"}, timeout=40).json()
        print(a["selic_pct"], b["selic_pct"])
        assert b["selic_pct"] < a["selic_pct"]

    def test_evento_antes_vencimento(self, cli):
        d = cli.get(f"{BASE}/indices/sugestao", params={"competencia": "03/2024", "evento": "2024-04-10"}, timeout=40).json()
        assert d["selic_pct"] is None and d["aliquota_pct"] == 14

    def test_evento_vazio_hoje(self, cli):
        d = cli.get(f"{BASE}/indices/sugestao", params={"competencia": "03/2024"}, timeout=40).json()
        assert d["evento"] == datetime.now().date().isoformat() or d["evento"][:7] == datetime.now().strftime("%Y-%m")

    @pytest.mark.parametrize("comp", ["13/2024", "3/2024", "abc", "00/2020"])
    def test_competencia_invalida(self, cli, comp):
        assert cli.get(f"{BASE}/indices/sugestao", params={"competencia": comp}, timeout=30).status_code == 422

    def test_data_inexistente(self, cli):
        r = cli.get(f"{BASE}/indices/sugestao", params={"competencia": "03/2024", "evento": "2026-02-30"}, timeout=30)
        assert r.status_code == 422 and "IX-01" in r.text

    def test_sem_login(self):
        assert requests.get(f"{BASE}/indices/sugestao", params={"competencia": "03/2024"}, timeout=30).status_code == 401


# --- office/assinaturas sem plano e apoio
class TestAssinaturas:
    def test_sem_plano_402(self, owner):
        antes = db.office_assinaturas.count_documents({"office_id": OFFICE})
        r = owner.post(f"{BASE}/office/assinaturas", files={"arquivo": ("TEST_doc.pdf", PDF, "application/pdf")},
                       data={"signatarios": json.dumps([{"nome": "TEST_X", "email": "delivered@resend.dev"}]), "nome": "TEST_doc"}, timeout=60)
        print(r.status_code, r.text[:200])
        assert r.status_code == 402 and "PL-01" in r.text
        assert db.office_assinaturas.count_documents({"office_id": OFFICE}) == antes

    def test_header_office_id_rejeitado_ou_ignorado(self, owner):
        r = owner.get(f"{BASE}/office/assinaturas", headers={"X-Office-Id": "of_outro"}, timeout=30)
        print("x-office-id", r.status_code, r.text[:150])
        assert r.status_code in (200, 400, 403)

    def test_listar(self, owner):
        r = owner.get(f"{BASE}/office/assinaturas", timeout=30)
        assert r.status_code == 200 and "itens" in r.json() and "office_id" not in json.dumps(r.json())

    def test_apoio_403(self):
        uid = f"TEST_apoio_{uuid.uuid4().hex[:6]}"
        tok = f"tok_{uuid.uuid4().hex}"
        now = datetime.now(timezone.utc)
        db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_ apoio", "role": "office", "created_at": now})
        db.user_sessions.insert_one({"session_token": tok, "user_id": uid, "expires_at": now + timedelta(hours=1), "created_at": now})
        db.office_members.insert_one({"office_id": OFFICE, "user_id": uid, "email": f"{uid.lower()}@exemplo.com", "role": "apoio", "status": "ativo", "created_at": now})
        try:
            r = requests.post(f"{BASE}/office/assinaturas", headers={"Authorization": f"Bearer {tok}"},
                              files={"arquivo": ("TEST_doc.pdf", PDF, "application/pdf")},
                              data={"signatarios": json.dumps([{"nome": "TEST_X", "email": "delivered@resend.dev"}])}, timeout=60)
            print(r.status_code, r.text[:200])
            assert r.status_code == 403 and "AS-05" in r.text
        finally:
            db.office_members.delete_one({"office_id": OFFICE, "user_id": uid})
            db.user_sessions.delete_one({"session_token": tok})
            db.users.delete_one({"user_id": uid})
