# Iter285: Relatório do caixa (PDF mensal para o contador) — contador e-mail, link do PDF, envio por e-mail, permissões.
# Depende de /tmp/ui284.json (rodar ui_setup_iter284.py setup antes). Só usa delivered@resend.dev para envio real.
import datetime as dt
import json
import os
import sys
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
load_dotenv("/app/frontend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
API = BASE + "/api"
SETUP = "/tmp/ui284.json"


@pytest.fixture(scope="module")
def ctx():
    if not os.path.exists(SETUP):
        pytest.skip("rodar ui_setup_iter284.py setup")
    d = json.load(open(SETUP))
    return d


def H(t):
    return {"Authorization": f"Bearer {t}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def apoio(ctx):
    """Usuário TEST_ com papel apoio no espaço empresa (criado e apagado aqui)."""
    import iter169_seed as seed
    uid, tok = seed.criar_usuario("TEST_ Iter285 apoio")
    seed.db.office_members.insert_one({"office_id": ctx["empresa"]["oid"], "user_id": uid, "email": "", "role": "apoio", "status": "ativo", "created_at": dt.datetime.utcnow()})
    yield tok
    seed.db.office_members.delete_many({"user_id": uid})
    seed.apagar(uid, [])


class TestContador:
    def test_invalid_email_422(self, ctx):
        r = requests.put(f"{API}/office/gestao/contador", json={"email": "nao-e-email"}, headers=H(ctx["empresa"]["tok"]))
        assert r.status_code == 422
        assert r.json()["detail"]["codigo"] == "CX-01"

    def test_enviar_sem_email_409(self, ctx):
        r = requests.put(f"{API}/office/gestao/contador", json={"email": ""}, headers=H(ctx["empresa"]["tok"]))
        assert r.status_code == 200
        r = requests.post(f"{API}/office/gestao/caixa-pdf/enviar", json={}, headers=H(ctx["empresa"]["tok"]))
        assert r.status_code == 409
        assert r.json()["detail"]["codigo"] == "CX-02"

    def test_save_and_persist(self, ctx):
        r = requests.put(f"{API}/office/gestao/contador", json={"email": "  Delivered@Resend.dev "}, headers=H(ctx["empresa"]["tok"]))
        assert r.status_code == 200 and r.json()["ok"] is True
        g = requests.get(f"{API}/office/gestao/impostos", headers=H(ctx["empresa"]["tok"]))
        assert g.status_code == 200
        assert g.json()["cfg"]["contador_email"] == "delivered@resend.dev"

    def test_contabil_403(self, ctx):
        r = requests.put(f"{API}/office/gestao/contador", json={"email": "delivered@resend.dev"}, headers=H(ctx["contabil"]["tok"]))
        assert r.status_code == 403

    def test_apoio_403(self, apoio):
        r = requests.put(f"{API}/office/gestao/contador", json={"email": "delivered@resend.dev"}, headers=H(apoio))
        assert r.status_code == 403


class TestLinkPdf:
    def test_link_and_pdf(self, ctx):
        r = requests.post(f"{API}/office/gestao/caixa-pdf/link", json={}, headers=H(ctx["empresa"]["tok"]))
        assert r.status_code == 200
        d = r.json()
        assert d["url"].startswith("/api/office/gestao/caixa-pdf/")
        assert d["mes"] == dt.date.today().strftime("%Y-%m")
        p = requests.get(BASE + d["url"])  # sem auth
        assert p.status_code == 200
        assert p.headers["content-type"].startswith("application/pdf")
        assert p.content[:5] == b"%PDF-"
        assert len(p.content) > 2000

    def test_link_with_month(self, ctx):
        r = requests.post(f"{API}/office/gestao/caixa-pdf/link", json={"mes": "2026-11"}, headers=H(ctx["empresa"]["tok"]))
        assert r.status_code == 200 and r.json()["mes"] == "2026-11"
        p = requests.get(BASE + r.json()["url"])
        assert p.status_code == 200 and p.content[:5] == b"%PDF-"

    def test_link_bad_month_422(self, ctx):
        r = requests.post(f"{API}/office/gestao/caixa-pdf/link", json={"mes": "11-2026"}, headers=H(ctx["empresa"]["tok"]))
        assert r.status_code == 422

    def test_invalid_ticket_403(self):
        r = requests.get(f"{API}/office/gestao/caixa-pdf/abc.def.ghi")
        assert r.status_code == 403

    def test_link_contabil_403(self, ctx):
        r = requests.post(f"{API}/office/gestao/caixa-pdf/link", json={}, headers=H(ctx["contabil"]["tok"]))
        assert r.status_code == 403

    def test_link_apoio_403(self, apoio):
        r = requests.post(f"{API}/office/gestao/caixa-pdf/link", json={}, headers=H(apoio))
        assert r.status_code == 403

    def test_link_no_auth_401(self):
        r = requests.post(f"{API}/office/gestao/caixa-pdf/link", json={})
        assert r.status_code in (401, 403)


class TestEnviar:
    def test_enviar_ok(self, ctx):
        requests.put(f"{API}/office/gestao/contador", json={"email": "delivered@resend.dev"}, headers=H(ctx["empresa"]["tok"])).raise_for_status()
        r = requests.post(f"{API}/office/gestao/caixa-pdf/enviar", json={}, headers=H(ctx["empresa"]["tok"]))
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["ok"] is True and d["para"] == "delivered@resend.dev"
        assert d["mes"] == dt.date.today().strftime("%Y-%m")

    def test_enviar_contabil_403(self, ctx):
        r = requests.post(f"{API}/office/gestao/caixa-pdf/enviar", json={}, headers=H(ctx["contabil"]["tok"]))
        assert r.status_code == 403

    def test_enviar_apoio_403(self, apoio):
        r = requests.post(f"{API}/office/gestao/caixa-pdf/enviar", json={}, headers=H(apoio))
        assert r.status_code == 403
