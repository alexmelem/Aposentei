# Iteração 254: página de PDF como imagem — POST /api/admin/calibracao/pagina e /api/office/leitura/pagina; 'local' na sugestão da leitura IA (unit).
import base64
import io
import os

import pytest
import requests
from dotenv import load_dotenv
from reportlab.pdfgen import canvas

load_dotenv("/app/frontend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")


def _pdf(n: int) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for i in range(n):
        c.drawString(100, 750, f"TEST_pagina {i + 1}")
        c.showPage()
    c.save()
    return buf.getvalue()


def _login(email, pw):
    r = requests.post(f"{BASE}/api/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login {email} falhou: {r.status_code}")
    return r.json()["session_token"]


@pytest.fixture(scope="module")
def admin():
    return {"Authorization": f"Bearer {_login('equipe@inssfacil.com', 'EquipeINSS2026')}"}


@pytest.fixture(scope="module")
def owner():
    t = _login("test_owner_desat@exemplo.com", "Teste123!")
    me = requests.get(f"{BASE}/api/office/me", headers={"Authorization": f"Bearer {t}"}, timeout=30)
    h = {"Authorization": f"Bearer {t}"}
    try:
        oid = me.json().get("office_id") or (me.json().get("office") or {}).get("office_id")
        if oid:
            h["X-Office-Id"] = oid
    except Exception:
        pass
    return h


@pytest.fixture(scope="module")
def cliente():
    return {"Authorization": f"Bearer {_login('teste@inssfacil.com', 'teste123')}"}


def _post(rota, headers, data: bytes, pagina="1", name="doc.pdf", mime="application/pdf"):
    return requests.post(f"{BASE}/api{rota}", headers=headers, files={"file": (name, data, mime)}, data={"pagina": pagina}, timeout=60)


def _png_ok(d):
    assert d["imagem"].startswith("data:image/png;base64,")
    raw = base64.b64decode(d["imagem"].split(",", 1)[1])
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
    return raw


class TestCalibPagina:
    def test_pagina_2_de_3(self, admin):
        r = _post("/admin/calibracao/pagina", admin, _pdf(3), "2")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["pagina"] == 2 and d["paginas"] == 3
        _png_ok(d)

    def test_paginas_diferentes_geram_imagens_diferentes(self, admin):
        p = _pdf(2)
        a = _post("/admin/calibracao/pagina", admin, p, "1").json()["imagem"]
        b = _post("/admin/calibracao/pagina", admin, p, "2").json()["imagem"]
        assert a != b

    def test_fora_do_intervalo_ajusta(self, admin):
        d = _post("/admin/calibracao/pagina", admin, _pdf(2), "9").json()
        assert d["pagina"] == 2 and d["paginas"] == 2
        d0 = _post("/admin/calibracao/pagina", admin, _pdf(2), "0").json()
        assert d0["pagina"] == 1
        dn = _post("/admin/calibracao/pagina", admin, _pdf(2), "-5").json()
        assert dn["pagina"] == 1

    def test_nao_pdf_400(self, admin):
        r = _post("/admin/calibracao/pagina", admin, b"\x89PNG\r\n\x1a\nxxxx", "1", "a.png", "image/png")
        assert r.status_code == 400 and r.json()["detail"] == "arquivo_invalido"

    def test_pdf_corrompido_400(self, admin):
        r = _post("/admin/calibracao/pagina", admin, b"%PDF-1.4 lixo lixo", "1")
        assert r.status_code == 400 and r.json()["detail"] == "pdf_ilegivel"

    def test_nao_admin_403(self, cliente):
        r = _post("/admin/calibracao/pagina", cliente, _pdf(1), "1")
        assert r.status_code == 403

    def test_sem_login_401(self):
        r = _post("/admin/calibracao/pagina", {}, _pdf(1), "1")
        assert r.status_code == 401


class TestOfficePagina:
    def test_dono_200(self, owner):
        r = _post("/office/leitura/pagina", owner, _pdf(3), "3")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["pagina"] == 3 and d["paginas"] == 3
        _png_ok(d)

    def test_sem_login_401(self):
        r = _post("/office/leitura/pagina", {}, _pdf(1), "1")
        assert r.status_code == 401

    def test_office_nao_pdf_400(self, owner):
        r = _post("/office/leitura/pagina", owner, b"GIF89a....", "1", "a.gif", "image/gif")
        assert r.status_code == 400

    def test_cliente_sem_escritorio_403(self, cliente):
        r = _post("/office/leitura/pagina", cliente, _pdf(1), "1")
        assert r.status_code == 403


class TestUnitLocal:
    def test_pagina_pdf_png_unit(self):
        import sys
        sys.path.insert(0, "/app/backend")
        try:
            import server
        except Exception as e:
            pytest.skip(f"import server falhou: {e}")
        png, total = server._pagina_pdf_png(_pdf(4), 99)
        assert total == 4 and png[:4] == b"\x89PNG"
