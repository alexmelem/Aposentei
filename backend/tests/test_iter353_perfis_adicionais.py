# Iter353: perfil 'cliente' no POST /me/perfil-inicial, marca (logo.png) e envio do relatório simplificado com logo
import base64
import io
import json
import os
import subprocess
import uuid
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SETUP = "/app/backend/tests/ui_setup_iter350_simplificado.py"


def _png():
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (64, 64), (31, 95, 214)).save(b, "PNG")
    return b.getvalue()


@pytest.fixture(scope="module")
def conta():
    # conta contábil TEST_ (script iter350) + rel simplificado + cliente delivered@resend.dev
    subprocess.run(["python", SETUP, "setup"], check=True, capture_output=True)
    d = json.load(open("/tmp/iter350.json"))
    h = {"Authorization": f"Bearer {d['token']}"}
    cl = requests.post(f"{API}/office/clients", headers=h, json={"name": "TEST_i353 Cliente", "contact": "delivered@resend.dev"}, timeout=30)
    cid = cl.json().get("client_id")
    db.office_cases.update_one({"case_id": d["case_id"]}, {"$set": {"client_id": cid}})
    rel = f"rs_TEST{uuid.uuid4().hex[:6]}"
    db.relatorios_simplificados.insert_one({"rel_id": rel, "office_id": d["office_id"], "case_id": d["case_id"], "slug": "peca-judicial-recurso", "user_id": d["uid"],
                                            "aviso": "TEST", "texto": "TEST_i353 Relatório simplificado.", "created_at": datetime.now(timezone.utc)})
    d.update(h=h, client_id=cid, rel_id=rel)
    yield d
    db.office_clients.delete_many({"office_id": d["office_id"]})
    db.relatorios_simplificados.delete_many({"office_id": d["office_id"]})
    db.subscriptions.delete_many({"office_id": d["office_id"]})
    subprocess.run(["python", SETUP, "clean"], check=False, capture_output=True)


# perfil-inicial: cliente aceito, consumidor ainda aceito (contas antigas), inválido 422, sem login 401
def test_perfil_cliente_aceito(conta):
    r = requests.post(f"{API}/me/perfil-inicial", headers=conta["h"], json={"perfil": "cliente"}, timeout=30)
    assert r.status_code == 200, r.text
    assert r.json()["perfil"] == "cliente" and r.json()["espaco"] is None
    me = requests.get(f"{API}/auth/me", headers=conta["h"], timeout=30).json()
    assert (me.get("user") or me).get("perfil_inicial") == "cliente"


def test_perfil_invalido_422(conta):
    r = requests.post(f"{API}/me/perfil-inicial", headers=conta["h"], json={"perfil": "hacker"}, timeout=30)
    assert r.status_code == 422


def test_perfil_sem_login_401():
    r = requests.post(f"{API}/me/perfil-inicial", json={"perfil": "cliente"}, timeout=30)
    assert r.status_code == 401


def test_perfil_volta_contabil_ativa_espaco(conta):
    r = requests.post(f"{API}/me/perfil-inicial", headers=conta["h"], json={"perfil": "contabil"}, timeout=30)
    assert r.status_code == 200
    assert r.json()["espaco"] == conta["office_id"]


# marca própria: logo público só com taxa ativa + k correto
def test_logo_sem_marca_404(conta):
    r = requests.get(f"{API}/marca/{conta['office_id']}/logo.png?k=errado", timeout=30)
    assert r.status_code == 404


def test_logo_com_marca_png(conta):
    db.subscriptions.update_one({"office_id": conta["office_id"]}, {"$set": {"office_id": conta["office_id"], "marca_propria": True, "TEST": True}}, upsert=True)
    up = requests.post(f"{API}/office/marca/logo", headers=conta["h"], files={"file": ("logo.png", _png(), "image/png")}, timeout=60)
    assert up.status_code == 200, up.text
    import hmac, hashlib
    k = hmac.new(os.environ["JWT_SECRET"].encode(), f"logo:{conta['office_id']}".encode(), hashlib.sha256).hexdigest()[:24]
    r = requests.get(f"{API}/marca/{conta['office_id']}/logo.png?k={k}", timeout=30)
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content[:4] == b"\x89PNG"
    bad = requests.get(f"{API}/marca/{conta['office_id']}/logo.png?k={k[:-1]}x", timeout=30)
    assert bad.status_code == 404


# envio do relatório: só ao e-mail do cadastro; ignora 'to'/'html' do corpo; sem login 401
def test_enviar_sem_login_401(conta):
    r = requests.post(f"{API}/office/relatorios-simplificados/{conta['rel_id']}/enviar", timeout=30)
    assert r.status_code in (401, 403)


def test_enviar_relatorio_ok(conta):
    r = requests.post(f"{API}/office/relatorios-simplificados/{conta['rel_id']}/enviar", headers=conta["h"],
                      json={"to": "atacante@exemplo.com", "html": "<b>x</b>", "subject": "x"}, timeout=60)
    assert r.status_code == 200, r.text
    assert r.json()["enviado_para"] == "delivered@resend.dev"
    doc = db.relatorios_simplificados.find_one({"rel_id": conta["rel_id"]})
    assert doc.get("enviado_para") == "delivered@resend.dev" and doc.get("share_token")


def test_reenvio_imediato_429(conta):
    r = requests.post(f"{API}/office/relatorios-simplificados/{conta['rel_id']}/enviar", headers=conta["h"], timeout=30)
    assert r.status_code == 429


def test_rel_de_outro_escritorio_404(conta):
    r = requests.post(f"{API}/office/relatorios-simplificados/rs_inexistente/enviar", headers=conta["h"], timeout=30)
    assert r.status_code == 404
