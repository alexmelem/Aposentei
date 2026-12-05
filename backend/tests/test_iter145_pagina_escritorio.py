"""Iter145: Página pública do escritório (GET/POST /api/office/pagina, GET /api/e/<slug>, GET /api/e/<slug>/logo).
Cria donos/membro TEST_ via /api/auth/signup (o conftest converte em CPF + PIN), escritórios TEST_ e apaga tudo por id no fim.
NÃO grava em db.base_aprovacoes nem na planilha. Rode com -n 0."""
import io
import os
import uuid
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
CRIADOS = {"users": [], "offices": []}
EST = {}


def conta(nome):
    em = f"test_it145_{nome}_{SUF}@exemplo.com"
    r = requests.post(f"{BASE}/auth/signup", json={"email": em, "password": "Teste123!", "name": f"TEST It145 {nome}", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    CRIADOS["users"].append(j["user"]["user_id"])
    return em, {"Authorization": f"Bearer {j['session_token']}"}


def escritorio(h, nome):
    r = requests.post(f"{BASE}/offices", json={"name": nome, "kind": "escritorio"}, headers=h, timeout=30)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    CRIADOS["offices"].append(oid)
    return oid


def png(rgb=(31, 90, 139)):
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGBA", (300, 120), (*rgb, 255)).save(b, "PNG")
    return b.getvalue()


@pytest.fixture(scope="module", autouse=True)
def setup_e_limpeza():
    em, h = conta("dono")
    EST["dono"] = h
    EST["office"] = escritorio(h, f"TEST Escritório Página Ação {SUF}")
    EST["slug"] = f"test-it145-{SUF}"
    _, h2 = conta("dono2")
    EST["dono2"] = h2
    EST["office2"] = escritorio(h2, f"TEST Outro Escritório {SUF}")
    # membro (advogado) do escritório 1
    em_m, hm = conta("membro")
    tok = requests.post(f"{BASE}/office/invites", json={"email": em_m, "role": "advogado"}, headers=h, timeout=30).json()["invite_token"]
    r = requests.post(f"{BASE}/offices/invites/{tok}/accept", headers=hm, timeout=30)
    assert r.status_code == 200, r.text
    EST["membro"] = hm
    yield
    if os.environ.get("KEEP_UI") == "1":
        import json
        json.dump({**CRIADOS, "slug": EST["slug"], "office": EST["office"]}, open("/tmp/it145_ui.json", "w"))
        return
    for oid in CRIADOS["offices"]:
        for c in ("offices", "office_members", "subscriptions", "credit_grants", "acesso_espaco_log"):
            DB[c].delete_many({"office_id": oid})
    for uid in CRIADOS["users"]:
        DB.users.delete_one({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})


def body(**kw):
    b = {"slug": EST["slug"], "sobre": "TEST Atendimento previdenciário.\n<script>alert(1)</script>", "whatsapp": "(11) 98765-4321",
         "email": "Contato@Exemplo.com", "cidade": "Campinas/SP", "publicada": True}
    b.update(kw)
    return b


# ---- GET inicial e sugestão de slug
def test_get_inicial_sugestao():
    r = requests.get(f"{BASE}/office/pagina", headers=EST["dono"], timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["slug"] == "" and j["publicada"] is False and j["caminho"] is None
    assert j["sugestao_slug"] == f"test-escritorio-pagina-acao-{SUF}", j["sugestao_slug"]


# ---- validações
@pytest.mark.parametrize("kw,status,cod", [({"slug": "admin"}, 422, "PG-01"), ({"email": "invalido@"}, 422, "PG-03"), ({"whatsapp": "1199"}, 422, "PG-04")])
def test_validacoes(kw, status, cod):
    r = requests.post(f"{BASE}/office/pagina", json=body(**kw), headers=EST["dono"], timeout=30)
    assert r.status_code == status, r.text
    assert r.json()["detail"]["codigo"] == cod


@pytest.mark.parametrize("slug", ["AB", "Maiuscula", "com espaco", "-hifen", "a" * 41])
def test_slug_formato_invalido(slug):
    r = requests.post(f"{BASE}/office/pagina", json=body(slug=slug), headers=EST["dono"], timeout=30)
    assert r.status_code == 422, r.text


def test_salvar_e_get():
    r = requests.post(f"{BASE}/office/pagina", json=body(), headers=EST["dono"], timeout=30)
    assert r.status_code == 200 and r.json()["ok"] is True, r.text
    j = requests.get(f"{BASE}/office/pagina", headers=EST["dono"], timeout=30).json()
    assert j["slug"] == EST["slug"] and j["publicada"] is True
    assert j["whatsapp"] == "11987654321" and j["email"] == "contato@exemplo.com" and j["cidade"] == "Campinas/SP"
    assert j["caminho"] == f"/api/e/{EST['slug']}"
    assert "atualizada_em" not in j


def test_slug_de_outro_409():
    r = requests.post(f"{BASE}/office/pagina", json=body(), headers=EST["dono2"], timeout=30)
    assert r.status_code == 409, r.text
    assert r.json()["detail"]["codigo"] == "PG-02"


def test_nao_dono_403():
    g = requests.get(f"{BASE}/office/pagina", headers=EST["membro"], timeout=30)
    assert g.status_code == 200 and g.json()["slug"] == EST["slug"], g.text
    r = requests.post(f"{BASE}/office/pagina", json=body(sobre="hack"), headers=EST["membro"], timeout=30)
    assert r.status_code == 403, r.text


def test_sem_login_401():
    assert requests.get(f"{BASE}/office/pagina", timeout=30).status_code in (401, 403)


# ---- página pública
def test_publica_sem_marca():
    r = requests.get(f"{BASE}/e/{EST['slug']}", timeout=30)
    assert r.status_code == 200 and "text/html" in r.headers["content-type"], r.text[:200]
    t = r.text
    assert f"TEST Escritório Página Ação {SUF}" in t
    assert "<script>alert(1)</script>" not in t and "&lt;script&gt;alert(1)&lt;/script&gt;" in t
    assert "https://wa.me/5511987654321" in t and "mailto:contato@exemplo.com" in t
    assert f"/api/conheca?ref={EST['slug']}" in t and "Como compartilhar o seu caso" in t
    assert "#1F5FD6" in t and "/logo'" not in t  # sem taxa: cor padrão e sem logo
    assert requests.get(f"{BASE}/e/{EST['slug']}/logo", timeout=30).status_code == 404


def test_publica_slug_maiusculo():
    assert requests.get(f"{BASE}/e/{EST['slug'].upper()}", timeout=30).status_code == 200


def test_publica_com_marca():
    DB.subscriptions.update_one({"office_id": EST["office"]}, {"$set": {"office_id": EST["office"], "marca_propria": True}}, upsert=True)
    h = EST["dono"]
    r = requests.post(f"{BASE}/office/marca", json={"cor": "#1F5A8B"}, headers=h, timeout=30)
    assert r.status_code == 200, r.text
    r = requests.post(f"{BASE}/office/marca/logo", files={"file": ("logo.png", png(), "image/png")}, headers=h, timeout=60)
    assert r.status_code == 200, r.text
    t = requests.get(f"{BASE}/e/{EST['slug']}", timeout=30).text
    assert "#1F5A8B" in t and f"/api/e/{EST['slug']}/logo" in t
    lg = requests.get(f"{BASE}/e/{EST['slug']}/logo", timeout=30)
    assert lg.status_code == 200 and lg.headers["content-type"] == "image/png" and lg.content[:4] == b"\x89PNG"


def test_despublicar_404():
    r = requests.post(f"{BASE}/office/pagina", json=body(publicada=False), headers=EST["dono"], timeout=30)
    assert r.status_code == 200
    assert requests.get(f"{BASE}/e/{EST['slug']}", timeout=30).status_code == 404
    assert requests.get(f"{BASE}/e/{EST['slug']}/logo", timeout=30).status_code == 404
    # deixa no ar para a UI
    requests.post(f"{BASE}/office/pagina", json=body(), headers=EST["dono"], timeout=30)


def test_inexistente_404():
    assert requests.get(f"{BASE}/e/nao-existe-{SUF}", timeout=30).status_code == 404
