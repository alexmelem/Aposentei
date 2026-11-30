# Iteração 96: textos do novo formato (marketplace/SaaS) no site público + sitemap/robots + telas do cliente sem planos
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlparse
import pytest
import requests

BASE = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0].rstrip('/')
API = BASE + "/api"
HOST = urlparse(BASE).netloc


def _text(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)))


@pytest.fixture(scope="module")
def pages():
    out = {}
    for p in ("conheca", "termos", "privacidade", "isencao"):
        r = requests.get(f"{API}/{p}", timeout=30)
        out[p] = (r.status_code, r.text)
    return out


# Landing pública /api/conheca
def test_conheca_ok_and_new_format(pages):
    code, html = pages["conheca"]
    assert code == 200
    t = _text(html)
    assert "cadastrad" in t.lower()
    assert "Sem mensalidade e sem percentual" in t


def test_conheca_no_planos(pages):
    t = _text(pages["conheca"][1]).lower()
    assert not re.search(r"\bplanos?\b", t), re.findall(r".{0,60}\bplanos?\b.{0,60}", t)[:5]


@pytest.mark.parametrize("p", ["conheca", "termos", "privacidade", "isencao"])
def test_no_localhost(pages, p):
    code, html = pages[p]
    assert code == 200
    assert "localhost" not in html and "127.0.0.1" not in html


@pytest.mark.parametrize("p", ["conheca", "termos", "privacidade", "isencao"])
def test_no_legacy_terms(pages, p):
    t = _text(pages[p][1]).lower()
    bad = []
    for term in ["apoio administrativo", "apoio jurídico", "suporte administrativo", "só paga se", "desconto no benefício"]:
        if term in t:
            bad.append(term)
    for m in re.finditer(r".{0,80}conveniad.{0,40}", t):
        if not re.search(r"\bn[ãa]o\b|nenhum|sem ", m.group(0)):
            bad.append(m.group(0))
    assert not bad, bad


# Sitemap e robots
def test_sitemap_valid():
    r = requests.get(f"{API}/sitemap.xml", timeout=20)
    assert r.status_code == 200 and "xml" in r.headers["content-type"]
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(r.content)
    urls = root.findall("s:url", ns)
    assert len(urls) == 7
    for u in urls:
        loc = u.find("s:loc", ns).text
        assert urlparse(loc).netloc == HOST and loc.startswith("https://"), loc
        assert u.find("s:lastmod", ns).text == "2026-11-28"


def test_sitemap_urls_resolve():
    r = requests.get(f"{API}/sitemap.xml", timeout=20)
    locs = re.findall(r"<loc>([^<]+)</loc>", r.text)
    bad = [(l, requests.get(l, timeout=30).status_code) for l in locs]
    assert all(c == 200 for _, c in bad), bad


def test_robots_points_to_sitemap():
    r = requests.get(f"{API}/robots.txt", timeout=20)
    assert r.status_code == 200
    assert f"Sitemap: https://{HOST}/api/sitemap.xml" in r.text


# Cliente sem contrato: /adhesion retorna nulo (frontend redireciona para /profissionais)
def test_client_adhesion_and_directory():
    tok = requests.post(f"{API}/auth/login", json={"email": "teste@inssfacil.com", "password": "teste123"}, timeout=20).json()["session_token"]
    h = {"Authorization": f"Bearer {tok}"}
    a = requests.get(f"{API}/adhesion", headers=h, timeout=20)
    assert a.status_code == 200
    print("adhesion:", a.text[:200])
    pr = requests.get(f"{API}/directory", headers=h, timeout=20)
    print("professionals:", pr.status_code, pr.text[:200])
