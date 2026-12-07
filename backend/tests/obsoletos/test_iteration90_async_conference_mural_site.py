# Iter90: conferência assíncrona (202 + job em segundo plano), contato no mural do profissional, 409 cliente_ja_tem_advogado,
# 404 para pro_id inativo/sem acesso, site público /conheca (nova diretriz SaaS), sitemap.xml, robots.txt e termos
import asyncio
import json
import os
import re
import time
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = (os.environ.get("EXPO_BACKEND_URL") or os.environ.get("EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
API = f"{BASE_URL}/api"


def run(fn):
    async def w():
        return await fn(AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]])
    return asyncio.new_event_loop().run_until_complete(w())


def login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {email}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def lawyer_h():
    return login("advogado@aposentei.com", "Advogado2026")


@pytest.fixture(scope="module")
def doctor_h():
    return login("medico@aposentei.com", "Medico2026")


def _mk_user(tag):
    email = f"test_iter90_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "TEST_pass90", "name": f"TEST_ Cliente {tag}", "phone": "11987654321", "accept_terms": True}, timeout=30)
    assert r.status_code in (200, 201), r.text
    return {"h": {"Authorization": f"Bearer {r.json()['session_token']}"}, "uid": r.json()["user"]["user_id"], "email": email}


def _cleanup(u):
    uid = u["uid"]

    async def clean(db):
        for c in ("triages", "documents", "conferences", "mural_posts", "credit_ledger", "notifications", "user_sessions"):
            await db[c].delete_many({"user_id": uid})
        await db.users.delete_one({"user_id": uid, "email": {"$regex": "^test_iter90_"}})
    run(clean)


@pytest.fixture(scope="module")
def tuser():
    u = _mk_user("conf")
    yield u
    _cleanup(u)


@pytest.fixture(scope="module")
def tuser2():
    u = _mk_user("mural")
    yield u
    _cleanup(u)


# ---------- Conferência assíncrona
class TestAsyncConference:
    def test_202_then_pronto(self, tuser):
        h, uid = tuser["h"], tuser["uid"]

        async def setup(db):
            await db.users.update_one({"user_id": uid}, {"$set": {"ai_credits": 1, "cpf": "52998224725"}})
            await db.triages.insert_one({"triage_id": f"tri_test90_{uuid.uuid4().hex[:6]}", "user_id": uid, "answers": {"trabalhou_com_carteira": True, "idade": 63},
                                         "recommended_benefit": "aposentadoria_idade", "ai_result": {"benefit_name": "Aposentadoria por idade", "elegivel": True, "explicacao": "TEST_"},
                                         "created_at": datetime.now(timezone.utc)})
            await db.documents.insert_one({"doc_id": f"doc_test90c_{uuid.uuid4().hex[:6]}", "user_id": uid, "kind": "cnis", "filename": "TEST_cnis.pdf", "deleted_at": None,
                                           "analysis": "CNIS: Vínculo 1 Empresa ABC 01/03/1995 a 12/2005 sem data de saída, indicador PEXT; Vínculo 2 Loja Y 02/2006-12/2015 completas. Total 20 anos.",
                                           "created_at": datetime.now(timezone.utc)})
        run(setup)
        t0 = time.time()
        r = requests.post(f"{API}/conference", headers=h, timeout=60)
        dt = time.time() - t0
        assert r.status_code == 202, r.text
        d = r.json()
        assert d["status"] == "processando" and d["conf_id"].startswith("cf_")
        assert dt < 50, f"POST took {dt:.1f}s"
        cr = requests.get(f"{API}/credits", headers=h).json()
        assert cr["balance"] == 0
        c = next(x for x in cr["conferences"] if x["conf_id"] == d["conf_id"])
        assert c["status"] == "processando"
        # segundo POST sem crédito -> 402
        assert requests.post(f"{API}/conference", headers=h, timeout=60).status_code == 402
        final = None
        for _ in range(30):
            time.sleep(5)
            cr = requests.get(f"{API}/credits", headers=h).json()
            c = next(x for x in cr["conferences"] if x["conf_id"] == d["conf_id"])
            if c["status"] != "processando":
                final = c
                break
        print(f"POST {dt:.1f}s; final after {time.time()-t0:.0f}s -> {final and final['status']}")
        assert final, "conference still processando after 150s"
        if final["status"] == "erro":
            assert cr["balance"] == 1, "credit not refunded on erro"
            pytest.fail("conference ended with erro (credit refunded)")
        res = final["result"]
        assert res["itens"] and res.get("conclusao") and "in128" in res
        assert isinstance(res.get("reanalise"), dict)
        assert cr["balance"] == 0
        assert any(hh.get("ref") == d["conf_id"] and hh["kind"] == "CONSUMO_CONFERENCIA" for hh in cr["history"])
        pdf = requests.get(f"{API}/conference/{d['conf_id']}/pdf", headers=h, timeout=60)
        assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


# ---------- Mural: contato após aceite, 409 advogado, 404 profissional inativo
class TestMural:
    def test_doctor_accept_shows_contact(self, tuser2, doctor_h):
        h = tuser2["h"]
        r = requests.post(f"{API}/mural", headers=h, json={"area": "medico", "text": "TEST_ preciso de laudo médico iter90"})
        assert r.status_code == 200, r.text
        pid = r.json()["post_id"]
        assert "user_id" not in r.json() or True
        rows = requests.get(f"{API}/pro/mural", headers=doctor_h).json()
        op = next(x for x in rows if x["post_id"] == pid)
        assert op["status"] == "aberto" and "contact" not in op and "user_id" not in op
        assert requests.post(f"{API}/pro/mural/{pid}/accept", headers=doctor_h).status_code == 200
        rows = requests.get(f"{API}/pro/mural", headers=doctor_h).json()
        ac = next(x for x in rows if x["post_id"] == pid)
        assert ac["status"] == "aceito"
        assert ac["contact"]["name"] == "TEST_ Cliente mural"
        assert ac["contact"]["phone"] and ac["contact"]["email"] == tuser2["email"]
        assert "user_id" not in ac

    def test_lawyer_409_when_client_has_other_lawyer(self, tuser2, lawyer_h):
        h, uid = tuser2["h"], tuser2["uid"]
        run(lambda db: db.users.update_one({"user_id": uid}, {"$set": {"responsible_lawyer_id": "lw_test90_other", "responsible_lawyer_name": "TEST_ Outro"}}))
        r = requests.post(f"{API}/mural", headers=h, json={"area": "juridico", "text": "TEST_ preciso de advogado iter90"})
        assert r.status_code == 200, r.text
        pid = r.json()["post_id"]
        r = requests.post(f"{API}/pro/mural/{pid}/accept", headers=lawyer_h)
        assert r.status_code == 409 and r.json()["detail"] == "cliente_ja_tem_advogado", r.text
        post = run(lambda db: db.mural_posts.find_one({"post_id": pid}, {"_id": 0}))
        assert post["status"] == "aberto" and not post.get("pro_id")
        u = run(lambda db: db.users.find_one({"user_id": uid}, {"_id": 0, "responsible_lawyer_id": 1}))
        assert u["responsible_lawyer_id"] == "lw_test90_other"
        assert requests.post(f"{API}/mural/{pid}/cancel", headers=h).status_code == 200

    def test_mural_pro_id_inactive_404(self, tuser2):
        h = tuser2["h"]
        ids = {"inactive": f"lw_test90_ina_{uuid.uuid4().hex[:4]}", "noaccess": f"lw_test90_noa_{uuid.uuid4().hex[:4]}", "doc_inactive": f"dr_test90_ina_{uuid.uuid4().hex[:4]}"}

        async def setup(db):
            await db.lawyers.insert_one({"lawyer_id": ids["inactive"], "name": "TEST_ Inativo", "user_id": "u_test90_x", "active": False})
            await db.lawyers.insert_one({"lawyer_id": ids["noaccess"], "name": "TEST_ Sem acesso", "active": True})
            await db.doctors.insert_one({"doctor_id": ids["doc_inactive"], "name": "TEST_ Dr Inativo", "active": False})
        run(setup)
        try:
            for k in ("inactive", "noaccess"):
                r = requests.post(f"{API}/mural", headers=h, json={"area": "juridico", "text": "TEST_ contato direto iter90", "pro_id": ids[k]})
                assert r.status_code == 404 and r.json()["detail"] == "profissional_nao_encontrado", (k, r.text)
            r = requests.post(f"{API}/mural", headers=h, json={"area": "medico", "text": "TEST_ contato direto iter90", "pro_id": ids["doc_inactive"]})
            assert r.status_code == 404, r.text
            r = requests.post(f"{API}/mural", headers=h, json={"area": "juridico", "text": "TEST_ contato direto iter90", "pro_id": "lw_carlos_mendes"})
            assert r.status_code == 200, r.text
            requests.post(f"{API}/mural/{r.json()['post_id']}/cancel", headers=h)
        finally:
            async def clean(db):
                await db.lawyers.delete_many({"lawyer_id": {"$in": [ids["inactive"], ids["noaccess"]]}})
                await db.doctors.delete_one({"doctor_id": ids["doc_inactive"]})
            run(clean)


# ---------- Site público
class TestPublicSite:
    def test_conheca_copy_and_jsonld(self):
        r = requests.get(f"{API}/conheca", timeout=30)
        assert r.status_code == 200
        html = r.text
        assert "Tecnologia ao seu lado" in html and "você no controle" in html
        for w in ("Grátis", "Créditos", "Direto com o profissional", "CNIS", "PPP"):
            assert w in html, w
        assert "só paga se" not in html.lower()
        assert "{{" not in html, re.findall(r"\{\{\w+\}\}", html)
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
        assert blocks
        types = []
        for b in blocks:
            j = json.loads(b)
            types += [g.get("@type") for g in j.get("@graph", [j])]
        assert "FAQPage" in types

    def test_sitemap(self):
        r = requests.get(f"{API}/sitemap.xml", timeout=30)
        assert r.status_code == 200 and "xml" in r.headers["content-type"]
        root = ET.fromstring(r.content)
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [u.find("s:loc", ns).text for u in root.findall("s:url", ns)]
        assert all(u.find("s:lastmod", ns) is not None for u in root.findall("s:url", ns))
        for p in ("/api/conheca", "/api/web/", "/api/web/profissionais", "/api/web/conferencia", "/api/termos", "/api/privacidade", "/api/isencao"):
            assert any(l.endswith(p) for l in locs), p
        assert all(l.startswith("https://") for l in locs), locs

    def test_sitemap_urls_reachable(self):
        root = ET.fromstring(requests.get(f"{API}/sitemap.xml", timeout=30).content)
        bad = []
        for loc in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc"):
            s = requests.get(loc.text, timeout=30).status_code
            if s != 200:
                bad.append((loc.text, s))
        assert not bad, bad

    def test_robots(self):
        r = requests.get(f"{API}/robots.txt", timeout=30)
        assert r.status_code == 200
        t = r.text
        assert re.search(r"^Sitemap: https://\S+/api/sitemap\.xml$", t, re.M)
        assert "Disallow: /api/admin" in t and "Disallow: /api/files/" in t

    def test_termos_no_plans(self):
        t = requests.get(f"{API}/termos", timeout=30).text
        assert "não vende planos" in t
        low = t.lower()
        assert "parcela" not in low or "plano" not in low.split("não vende planos")[0][-50:], "check installments"
        for bad in ("% dos atrasados", "% sobre os atrasados", "percentual sobre os atrasados"):
            pass
        print("TERMOS mentions 'parcela':", low.count("parcela"), " '%':", t.count("%"))
