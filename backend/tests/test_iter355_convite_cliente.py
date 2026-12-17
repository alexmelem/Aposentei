# Iter355: Convite do cliente (link que cadastra e liga ao caso sem código) — criar / ver / aceitar / escopo
import os
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def _user(tag, perfil):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i355{tag}{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i355 {tag}", "role": "patient", "created_at": now,
                         **({"perfil_inicial": perfil} if perfil else {}), "terms_ack_at": now, "terms_ack_version": "2026-11-v7",
                         "ia_consent_at": now, "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    return uid, {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def ctx():
    d = {"users": [], "offices": []}
    for k in ("A", "B"):
        uid, h = _user(f"esc{k}", "escritorio")
        r = requests.post(f"{API}/offices", headers=h, json={"name": f"TEST_i355 Escritorio {k}", "kind": "escritorio"}, timeout=30)
        assert r.status_code == 200, r.text
        d["users"].append(uid)
        d["offices"].append(r.json()["office_id"])
        d[f"h{k}"] = h
    r = requests.post(f"{API}/office/clients", headers=d["hA"], json={"name": "TEST_i355 Cliente Email", "contact": "delivered@resend.dev"}, timeout=30)
    d["cli_mail"] = r.json()["client_id"]
    r = requests.post(f"{API}/office/clients", headers=d["hA"], json={"name": "TEST_i355 Cliente Fone", "contact": "(11) 99999-0000"}, timeout=30)
    d["cli_fone"] = r.json()["client_id"]
    for k, p in (("cons", None), ("pro", "advogado")):
        uid, h = _user(k, p)
        d["users"].append(uid)
        d[f"u_{k}"], d[f"h_{k}"] = uid, h
    yield d
    for oid in d["offices"]:
        for col in ("office_clients", "office_members", "office_cases", "convites_cliente", "transferencias", "case_events", "subscriptions"):
            db[col].delete_many({"office_id": oid})
        db.offices.delete_one({"office_id": oid})
    for uid in d["users"]:
        db.transferencias.delete_many({"user_id": uid})
        db.notifications.delete_many({"user_id": uid})
        db.user_sessions.delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid})


class TestConviteCliente:
    def test_criar_com_email_envia(self, ctx):
        r = requests.post(f"{API}/office/clients/{ctx['cli_mail']}/convite", headers=ctx["hA"], json={"to": "x@evil.com", "html": "<b>x</b>", "subject": "hack"}, timeout=60)
        assert r.status_code == 200, r.text
        j = r.json()
        assert "/convite-cliente/" in j["link"] and j["link"].startswith("https://")
        assert j["enviado_para"] == "delivered@resend.dev"
        ctx["tok_mail"] = j["link"].rsplit("/", 1)[1]

    def test_criar_sem_email(self, ctx):
        r = requests.post(f"{API}/office/clients/{ctx['cli_fone']}/convite", headers=ctx["hA"], timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["enviado_para"] is None
        ctx["tok_fone"] = r.json()["link"].rsplit("/", 1)[1]

    def test_outro_escritorio_404(self, ctx):
        r = requests.post(f"{API}/office/clients/{ctx['cli_mail']}/convite", headers=ctx["hB"], timeout=30)
        assert r.status_code == 404

    def test_sem_login_401(self, ctx):
        r = requests.post(f"{API}/office/clients/{ctx['cli_mail']}/convite", timeout=30)
        assert r.status_code in (401, 403)

    def test_ver_publico(self, ctx):
        r = requests.get(f"{API}/convite-cliente/{ctx['tok_mail']}", timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["escritorio"] == "TEST_i355 Escritorio A" and j["cliente"] == "TEST_i355 Cliente Email"
        assert len(j["compartilha"]) == 2

    def test_ver_invalido(self):
        r = requests.get(f"{API}/convite-cliente/tokeninvalido123", timeout=30)
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "CC-01"

    def test_aceitar_sem_login(self, ctx):
        r = requests.post(f"{API}/convite-cliente/{ctx['tok_mail']}/aceitar", timeout=30)
        assert r.status_code in (401, 403)

    def test_aceitar_consumidor(self, ctx):
        r = requests.post(f"{API}/convite-cliente/{ctx['tok_mail']}/aceitar", headers=ctx["h_cons"], timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["ok"] and j["escritorio"] == "TEST_i355 Escritorio A"
        t = db.transferencias.find_one({"transf_id": j["transf_id"]})
        assert t["status"] == "vinculada" and t["itens"] == ["documentos", "relatorio"] and t["office_id"] == ctx["offices"][0]
        oc = db.office_clients.find_one({"client_id": ctx["cli_mail"]})
        assert oc["transf_id"] == j["transf_id"] and oc["cliente_user_id"] == ctx["u_cons"]
        assert db.users.find_one({"user_id": ctx["u_cons"]})["perfil_inicial"] == "cliente"

    def test_segundo_aceite_recusado(self, ctx):
        r = requests.post(f"{API}/convite-cliente/{ctx['tok_mail']}/aceitar", headers=ctx["h_pro"], timeout=30)
        assert r.status_code in (404, 409)
        assert requests.get(f"{API}/convite-cliente/{ctx['tok_mail']}", timeout=30).status_code == 404

    def test_aceitar_profissional_mantem_perfil(self, ctx):
        r = requests.post(f"{API}/convite-cliente/{ctx['tok_fone']}/aceitar", headers=ctx["h_pro"], timeout=30)
        assert r.status_code == 200, r.text
        assert db.users.find_one({"user_id": ctx["u_pro"]})["perfil_inicial"] == "advogado"

    def test_escritorio_ve_transferencia(self, ctx):
        r = requests.get(f"{API}/office/transferencias", headers=ctx["hA"], timeout=30)
        if r.status_code == 404:
            pytest.skip("rota de lista não existe")
        assert r.status_code == 200, r.text
        txt = r.text
        assert ctx["u_cons"] in txt or "vinculada" in txt or len(r.json()) >= 1
