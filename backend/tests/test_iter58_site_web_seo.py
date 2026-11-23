# Iteration 58: landing (/api/conheca), SEO (sitemap/robots), web app static (/api/web), promo video, launch cleanup accounts
import json, os, re, uuid
import xml.etree.ElementTree as ET
import pytest, requests


def _base():
    b = os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL")
    if not b:
        for line in open("/app/frontend/.env"):
            if line.startswith("EXPO_PUBLIC_BACKEND_URL="):
                b = line.split("=", 1)[1].strip().strip('"')
    return b.rstrip("/")


BASE = _base()
S = requests.Session()


# Landing page
class TestLanding:
    def test_store_notice_and_buttons(self):
        r = S.get(f"{BASE}/api/conheca", timeout=30)
        assert r.status_code == 200
        h = r.text
        assert "O app estará disponível na Google Play e na App Store a partir de janeiro de 2027" in h
        assert "Fazer minha análise grátis pelo site" in h and "Começar agora pelo site" in h
        hrefs = re.findall(r"href='([^']+)'>(?:Fazer minha análise grátis pelo site|Começar agora pelo site)", h)
        assert len(hrefs) >= 2
        for u in hrefs:
            assert u == f"{BASE}/api/web/", u

    def test_ref_propagates(self):
        h = S.get(f"{BASE}/api/conheca?ref=ABC", timeout=30).text
        hrefs = re.findall(r"href='([^']+)'>(?:Fazer minha análise grátis pelo site|Começar agora pelo site)", h)
        assert hrefs and all(u == f"{BASE}/api/web/?ref=ABC" for u in hrefs), hrefs

    def test_seo_head(self):
        h = S.get(f"{BASE}/api/conheca", timeout=30).text
        head = h.split("</head>")[0]
        assert re.search(r"<link[^>]+rel=['\"]canonical['\"]", head)
        assert re.search(r"<meta[^>]+name=['\"]robots['\"][^>]+content=['\"]index,\s*follow", head)
        assert re.search(r"<meta[^>]+property=['\"]og:url['\"]", head)
        blocks = re.findall(r"<script[^>]+application/ld\+json[^>]*>(.*?)</script>", h, re.S)
        assert blocks
        for b in blocks:
            json.loads(b)


# SEO
class TestSeo:
    def test_sitemap(self):
        r = S.get(f"{BASE}/api/sitemap.xml", timeout=30)
        assert r.status_code == 200 and "xml" in r.headers["content-type"]
        root = ET.fromstring(r.content)
        locs = [e.text for e in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
        for p in ["/api/conheca", "/api/web/", "/api/termos", "/api/privacidade"]:
            assert f"{BASE}{p}" in locs, (p, locs)

    def test_robots(self):
        r = S.get(f"{BASE}/api/robots.txt", timeout=30)
        assert r.status_code == 200
        assert f"Sitemap: {BASE}/api/sitemap.xml" in r.text


# Web app static
class TestWebStatic:
    def test_index_and_spa_fallback(self):
        for p in ["/api/web/", "/api/web", "/api/web/plans", "/api/web/laudo", "/api/web/quiz"]:
            r = S.get(f"{BASE}{p}", timeout=30)
            assert r.status_code == 200, p
            assert '<div id="root">' in r.text, p

    def test_js_bundle_cache(self):
        idx = S.get(f"{BASE}/api/web/", timeout=30).text
        srcs = re.findall(r'src="(/api/web/_expo/static/js/[^"]+)"', idx)
        assert srcs
        for s in srcs:
            r = S.get(f"{BASE}{s}", timeout=60)
            assert r.status_code == 200
            assert "max-age=31536000" in r.headers.get("cache-control", "")
            assert "javascript" in r.headers.get("content-type", "")

    @pytest.mark.parametrize("p", ["/api/web/..%2Fserver.py", "/api/web/%2E%2E/server.py", "/api/web/..%2F..%2Fbackend%2Fserver.py",
                                   "/api/web/..%2F.env", "/api/web/%2e%2e%2f.env"])
    def test_traversal(self, p):
        r = S.get(f"{BASE}{p}", timeout=30)
        assert r.status_code in (200, 404)
        assert "FastAPI" not in r.text and "MONGO_URL" not in r.text and "import " not in r.text[:2000]


# Promo video
def test_video():
    r = S.get(f"{BASE}/api/media/aposentei_comercial_30s.mp4", timeout=60)
    assert r.status_code == 200 and r.headers["content-type"] == "video/mp4"
    assert len(r.content) > 100_000


# Accounts kept after launch cleanup + signup via site works with login
class TestAccounts:
    @pytest.mark.parametrize("email,pwd", [("teste@inssfacil.com", "teste123"), ("equipe@inssfacil.com", "EquipeINSS2026"),
                                           ("medico@aposentei.com", "Medico2026"), ("revisao@aposentei.com", "Revisao2026")])
    def test_login(self, email, pwd):
        r = S.post(f"{BASE}/api/auth/login", json={"email": email, "password": pwd}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json().get("session_token")
