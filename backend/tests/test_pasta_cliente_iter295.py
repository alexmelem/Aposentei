# Pasta do cliente (iter 295): abrir/baixar assinado, links de compartilhamento públicos, resumo mensal por e-mail
import json
import os
import subprocess
import sys
from datetime import datetime

import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
SEED = os.path.join(os.path.dirname(__file__), "pasta_seed_iter295.py")
OWNER = {"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}
OTHER = {"email": "teste@inssfacil.com", "password": "teste123"}


def _login(c):
    r = requests.post(f"{BASE_URL}/api/auth/login", json=c, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["session_token"]


def _h(t):
    return {"Authorization": f"Bearer {t}"}


@pytest.fixture(scope="module")
def ctx():
    t = _login(OWNER)
    me = requests.get(f"{BASE_URL}/api/auth/me", headers=_h(t), timeout=30).json()
    out = {"t": t, "uid": me["user_id"], "cids": []}
    for nome, email in (("TEST_PastaPy_Email", "delivered@resend.dev"), ("TEST_PastaPy_SemEmail", "")):
        cid = requests.post(f"{BASE_URL}/api/office/clients", headers=_h(t), json={"name": nome}, timeout=30).json()["client_id"]
        out["cids"].append(cid)
    # office_id do cliente criado
    sys.path.insert(0, "/app/backend")
    from pymongo import MongoClient
    load_dotenv('/app/backend/.env')
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    out["office_id"] = db.office_clients.find_one({"client_id": out["cids"][0]})["office_id"]
    seeds = []
    for cid, email in zip(out["cids"], ["delivered@resend.dev", ""]):
        args = [sys.executable, SEED, "seed", out["office_id"], cid, out["uid"]] + ([email] if email else [])
        res = subprocess.run(args, capture_output=True, text=True, cwd="/app/backend", timeout=120)
        seeds.append(json.loads(res.stdout.strip().splitlines()[-1]))
    out["docs"], out["docs2"] = seeds
    out["cid"], out["cid2"] = out["cids"]
    yield out
    subprocess.run([sys.executable, SEED, "cleanup", *out["cids"]], capture_output=True, text=True, cwd="/app/backend", timeout=120)


class TestAbrir:
    def test_abrir_signed_inline_and_download(self, ctx):
        r = requests.post(f"{BASE_URL}/api/office/clients/{ctx['cid']}/docs/{ctx['docs']['pdf']}/abrir", headers=_h(ctx["t"]), timeout=30)
        assert r.status_code == 200, r.text
        url = r.json()["url"]
        assert url.startswith(f"/api/pasta/arquivo/{ctx['docs']['pdf']}?e=")
        f = requests.get(BASE_URL + url, timeout=30)
        assert f.status_code == 200
        assert f.content.startswith(b"%PDF")
        assert f.headers["content-disposition"].startswith("inline")
        assert "pdf" in f.headers["content-type"]
        f2 = requests.get(BASE_URL + url + "&baixar=1", timeout=30)
        assert f2.status_code == 200 and f2.headers["content-disposition"].startswith("attachment")
        assert "TEST_NFSe_001.pdf" in f2.headers["content-disposition"]

    def test_abrir_xml(self, ctx):
        r = requests.post(f"{BASE_URL}/api/office/clients/{ctx['cid']}/docs/{ctx['docs']['xml']}/abrir", headers=_h(ctx["t"]), timeout=30)
        f = requests.get(BASE_URL + r.json()["url"] + "&baixar=1", timeout=30)
        assert f.status_code == 200 and b"<nfse>" in f.content
        assert "xml" in f.headers["content-type"]

    def test_tampered_signature_403(self, ctx):
        url = requests.post(f"{BASE_URL}/api/office/clients/{ctx['cid']}/docs/{ctx['docs']['pdf']}/abrir", headers=_h(ctx["t"]), timeout=30).json()["url"]
        bad = url[:-4] + ("0000" if not url.endswith("0000") else "1111")
        assert requests.get(BASE_URL + bad, timeout=30).status_code == 403
        # signature of one doc reused for another doc
        other = url.replace(ctx["docs"]["pdf"], ctx["docs"]["xml"])
        assert requests.get(BASE_URL + other, timeout=30).status_code == 403
        # expired
        assert requests.get(f"{BASE_URL}/api/pasta/arquivo/{ctx['docs']['pdf']}?e=1000&s=abc", timeout=30).status_code == 403

    def test_abrir_unauth_and_other_user(self, ctx):
        assert requests.post(f"{BASE_URL}/api/office/clients/{ctx['cid']}/docs/{ctx['docs']['pdf']}/abrir", timeout=30).status_code in (401, 403)
        t2 = _login(OTHER)
        r = requests.post(f"{BASE_URL}/api/office/clients/{ctx['cid']}/docs/{ctx['docs']['pdf']}/abrir", headers=_h(t2), timeout=30)
        assert r.status_code in (403, 404), r.text

    def test_abrir_doc_of_other_client_404(self, ctx):
        r = requests.post(f"{BASE_URL}/api/office/clients/{ctx['cid']}/docs/{ctx['docs2']['pdf']}/abrir", headers=_h(ctx["t"]), timeout=30)
        assert r.status_code == 404


class TestLinks:
    def test_link_lifecycle_fiscal(self, ctx):
        h = _h(ctx["t"])
        r = requests.post(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/links", headers=h, json={"dias": 7, "so_fiscal": True}, timeout=30)
        assert r.status_code == 200, r.text
        lk = r.json()
        assert lk["so_fiscal"] is True and lk["url"] == f"/api/pasta/p/{lk['token']}" and lk["acessos"] == 0
        ls = requests.get(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/links", headers=h, timeout=30).json()
        assert any(x["token"] == lk["token"] for x in ls["links"]) and ls["tem_email"] is True
        page = requests.get(BASE_URL + lk["url"], timeout=30)
        assert page.status_code == 200 and "text/html" in page.headers["content-type"]
        mes = datetime.now().strftime("%m")
        assert "Dezembro de 2026" in page.text or mes in page.text
        assert ctx["docs"]["pdf"] in page.text and ctx["docs"]["xml"] in page.text
        assert ctx["docs"]["outro"] not in page.text  # so_fiscal exclui não fiscais
        assert "TEST_PastaPy_Email" in page.text
        f = requests.get(f"{BASE_URL}{lk['url']}/{ctx['docs']['pdf']}?baixar=1", timeout=30)
        assert f.status_code == 200 and f.headers["content-disposition"].startswith("attachment")
        assert requests.get(f"{BASE_URL}{lk['url']}/{ctx['docs']['outro']}", timeout=30).status_code == 404
        assert requests.get(f"{BASE_URL}{lk['url']}/{ctx['docs2']['pdf']}", timeout=30).status_code == 404  # doc de outro cliente
        ls2 = requests.get(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/links", headers=h, timeout=30).json()
        assert [x for x in ls2["links"] if x["token"] == lk["token"]][0]["acessos"] >= 1
        d = requests.delete(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/links/{lk['token']}", headers=h, timeout=30)
        assert d.status_code == 200
        assert requests.get(BASE_URL + lk["url"], timeout=30).status_code == 404
        assert requests.get(f"{BASE_URL}{lk['url']}/{ctx['docs']['pdf']}", timeout=30).status_code == 404
        assert requests.delete(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/links/{lk['token']}", headers=h, timeout=30).status_code == 404

    def test_link_tudo_includes_non_fiscal(self, ctx):
        h = _h(ctx["t"])
        lk = requests.post(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/links", headers=h, json={"dias": 30, "so_fiscal": False}, timeout=30).json()
        page = requests.get(BASE_URL + lk["url"], timeout=30).text
        assert ctx["docs"]["outro"] in page
        assert requests.get(f"{BASE_URL}{lk['url']}/{ctx['docs']['outro']}", timeout=30).status_code == 200
        requests.delete(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/links/{lk['token']}", headers=h, timeout=30)

    def test_link_validation_and_isolation(self, ctx):
        h = _h(ctx["t"])
        assert requests.post(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/links", headers=h, json={"dias": 91}, timeout=30).status_code == 422
        assert requests.post(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/links", headers=h, json={"mes": "2026-1"}, timeout=30).status_code == 422
        assert requests.get(f"{BASE_URL}/api/pasta/p/naoexiste123", timeout=30).status_code == 404
        t2 = _login(OTHER)
        assert requests.get(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/links", headers=_h(t2), timeout=30).status_code in (403, 404)
        assert requests.post(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/links", headers=_h(t2), json={}, timeout=30).status_code in (403, 404)

    def test_link_mes_filter(self, ctx):
        h = _h(ctx["t"])
        lk = requests.post(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/links", headers=h, json={"mes": "2020-01"}, timeout=30).json()
        page = requests.get(BASE_URL + lk["url"], timeout=30).text
        assert ctx["docs"]["pdf"] not in page and "Ainda não há arquivos" in page
        requests.delete(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/links/{lk['token']}", headers=h, timeout=30)


class TestResumo:
    def test_resumo_toggle(self, ctx):
        h = _h(ctx["t"])
        r = requests.put(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/resumo", headers=h, json={"ativo": True}, timeout=30)
        assert r.status_code == 200 and r.json()["resumo_mensal"] is True
        assert requests.get(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/links", headers=h, timeout=30).json()["resumo_mensal"] is True
        requests.put(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/resumo", headers=h, json={"ativo": False}, timeout=30)
        assert requests.get(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/links", headers=h, timeout=30).json()["resumo_mensal"] is False

    def test_resumo_errors_and_send(self, ctx):
        h = _h(ctx["t"])
        r = requests.post(f"{BASE_URL}/api/office/clients/{ctx['cid2']}/pasta/resumo/enviar", headers=h, json={"mes": "2026-12"}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PR-01"
        r = requests.post(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/resumo/enviar", headers=h, json={}, timeout=30)  # mês passado vazio
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PR-02"
        t2 = _login(OTHER)
        assert requests.post(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/resumo/enviar", headers=_h(t2), json={"mes": "2026-12"}, timeout=30).status_code in (403, 404)
        # campos extras (to/subject/html) são ignorados
        r = requests.post(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/resumo/enviar", headers=h,
                          json={"mes": "2026-12", "to": "attacker@evil.com", "subject": "x", "html": "<b>x</b>"}, timeout=60)
        assert r.status_code == 200, r.text
        assert r.json()["arquivos"] == 2 and r.json()["mes"] == "2026-12"
        r = requests.post(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/resumo/enviar", headers=h, json={"mes": "2026-12"}, timeout=30)
        assert r.status_code == 429 and r.json()["detail"]["codigo"] == "PR-03"
        ls = requests.get(f"{BASE_URL}/api/office/clients/{ctx['cid']}/pasta/links", headers=h, timeout=30).json()
        assert ls["resumo_enviado"] == "2026-12"
        assert any(x["origem"] == "resumo_manual" and x["mes"] == "2026-12" for x in ls["links"])
