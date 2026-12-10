# Iter 235: aceite da IA no escritório (office/leitura/ia -> 428 sem aceite) e regressão rápida de rotas do cliente
import os

import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"


def _login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def test_office_leitura_428_e_aceite_final():
    h = _login("test_owner_desat@exemplo.com", "Teste123!")
    requests.post(f"{API}/me/consentimento-ia", json={"aceito": False}, headers=h, timeout=30)
    offs = requests.get(f"{API}/offices/mine", headers=h, timeout=30)
    oid = None
    if offs.status_code == 200:
        j = offs.json()
        lst = j if isinstance(j, list) else j.get("offices") or j.get("items") or []
        oid = (lst[0].get("office_id") if lst else None)
    hh = dict(h, **({"X-Office-Id": oid} if oid else {}))
    r = requests.post(f"{API}/office/leitura/ia", headers=hh, data={"documento": "CNIS"},
                      files={"file": ("TEST_cnis.pdf", open("/tmp/TEST_cnis.pdf", "rb"), "application/pdf")}, timeout=60)
    ok = requests.post(f"{API}/me/consentimento-ia", json={"aceito": True}, headers=h, timeout=30)  # deixa COM aceite
    assert ok.status_code == 200 and ok.json().get("ia_consent_at")
    assert r.status_code == 428, f"{r.status_code} {r.text[:200]} office={oid}"


def test_cliente_rotas_regressao():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    for p in ["/auth/me", "/documents", "/cnis/support"]:
        x = requests.get(f"{API}{p}", headers=h, timeout=30)
        assert x.status_code == 200, f"{p} {x.status_code}"
    ok = requests.post(f"{API}/me/consentimento-ia", json={"aceito": True}, headers=h, timeout=30)
    assert ok.json().get("ia_consent_at")
