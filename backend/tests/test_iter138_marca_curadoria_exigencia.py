"""Iter138: (1) marca própria do escritório no PDF/Word das peças + cores sugeridas pelo logo; (2) curadoria real aprovada (12 atos citáveis, 39 teses);
(3) avisos de prazo da exigência do INSS. Pré-requisito: python ui_setup_iter134.py setup (/tmp/it133_ui.json com recurso guiado do cliente). IA real.
NÃO grava em db.base_aprovacoes. Limpa só ids criados aqui. Rode com -p no:xdist ou -n 0."""
import io
import json
import os
import re
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))
from test_iter123_servicos_perfis import BASE, DB

S = json.load(open("/tmp/it133_ui.json"))
EST = {}
CRIADOS = {"pecas": [], "sub": None, "brand": None}
TEXTO = "O INSS pede a CTPS com todos os vínculos e o PPP da empresa X, prazo de 30 dias"
HEX = re.compile(r"^#[0-9A-F]{6}$")
TZ = ZoneInfo(os.environ.get("TZ_NAME") or "America/Sao_Paulo")


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw}, timeout=30)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def limpeza():
    off = DB.offices.find_one({"office_id": S["office_id"]}, {"_id": 0, "brand_color": 1, "brand_logo_path": 1, "brand_cores_sugeridas": 1})
    CRIADOS["brand"] = off
    yield
    for p in CRIADOS["pecas"]:
        DB.pecas.delete_one({"peca_id": p})
    if CRIADOS["sub"] == "created":
        DB.subscriptions.delete_one({"office_id": S["office_id"]})
    elif CRIADOS["sub"] is not None:
        DB.subscriptions.update_one({"office_id": S["office_id"]}, {"$set": {"marca_propria": CRIADOS["sub"]}})
    DB.notifications.delete_many({"user_id": S["uid"], "title": "Prazo da exigência do INSS"})


@pytest.fixture(scope="module")
def cli():
    return login(S["email"], "TEST_senha123")


@pytest.fixture(scope="module")
def esc():
    return {**login(S["o_email"], "TEST_senha123"), "X-Office-Id": S["office_id"]}


@pytest.fixture(scope="module")
def adm():
    return login("equipe@inssfacil.com", "EquipeINSS2026")


def _logo_colorido():
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (200, 100), (255, 255, 255, 255))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 120, 100], fill=(200, 30, 40, 255))  # vermelho dominante
    d.rectangle([120, 0, 200, 60], fill=(20, 90, 170, 255))  # azul
    d.rectangle([120, 60, 200, 100], fill=(0, 0, 0, 255))  # preto (não pode virar sugestão)
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def _pdf_texto(data):
    from pypdf import PdfReader
    r = PdfReader(io.BytesIO(data))
    return "\n".join(p.extract_text() or "" for p in r.pages)


def _pdf_imgs(data):
    from pypdf import PdfReader
    return sum(len(p.images) for p in PdfReader(io.BytesIO(data)).pages)


def _office_peca():
    if "opid" not in EST:
        base = DB.pecas.find_one({"peca_id": S["peca_id"]}, {"_id": 0, "exigencias": 0})
        pid = f"TEST_pc_{uuid.uuid4().hex[:8]}"
        DB.pecas.insert_one({**base, "peca_id": pid, "user_id": S["o_uid"], "office_id": S["office_id"], "case_id": S["case_id"],
                          "validada": {"nome": "TEST_ adv", "por": S["o_uid"], "em": datetime.now(timezone.utc), "em_txt": "5 de dezembro de 2026", "versao": 1}})
        CRIADOS["pecas"].append(pid)
        EST["opid"] = pid
    return EST["opid"]


def _arquivo(h, fmt, pid=None, office=True):
    url = f"{BASE}/office/pecas/{pid or _office_peca()}/arquivo" if office else f"{BASE}/pecas/{pid}/arquivo"
    r = requests.get(url, params={"formato": fmt}, headers=h, timeout=60)
    assert r.status_code == 200, r.text[:300]
    return r.content


def _office_name():
    return DB.offices.find_one({"office_id": S["office_id"]}, {"_id": 0, "name": 1})["name"]


# --- Marca nos recursos (PDF e Word)
class TestMarca:
    def test_sem_marca_pdf_aposentei(self, esc):
        assert requests.get(f"{BASE}/office/marca", headers=esc, timeout=30).json()["ativa"] is False
        t = _pdf_texto(_arquivo(esc, "pdf"))
        assert "Aposent" in t.split("\n")[0] or "Aposentei" in t[:200], t[:200]

    def test_sem_marca_docx_sem_cabecalho(self, esc):
        from docx import Document
        d = Document(io.BytesIO(_arquivo(esc, "docx")))
        assert _office_name() not in " ".join(p.text for p in d.sections[0].header.paragraphs)

    def test_logo_cores_sugeridas(self, esc):
        sub = DB.subscriptions.find_one({"office_id": S["office_id"]}, {"_id": 0, "marca_propria": 1})
        CRIADOS["sub"] = "created" if sub is None else bool(sub.get("marca_propria"))
        DB.subscriptions.update_one({"office_id": S["office_id"]}, {"$set": {"office_id": S["office_id"], "marca_propria": True}}, upsert=True)
        r = requests.post(f"{BASE}/office/marca/logo", files={"file": ("TEST_logo.png", _logo_colorido(), "image/png")}, headers=esc, timeout=60)
        assert r.status_code == 200, r.text
        cs = r.json()["cores_sugeridas"]
        print("cores_sugeridas", cs)
        assert cs and all(HEX.match(c) for c in cs), cs
        assert not {"#FFFFFF", "#000000"} & set(cs)
        for c in cs:
            rgb = [int(c[i:i + 2], 16) for i in (1, 3, 5)]
            assert 20 < sum(rgb) / 3 < 235, c  # nem quase branco nem quase preto
        # vermelho é a cor dominante do logo -> primeira sugestão avermelhada
        r0, g0, b0 = (int(cs[0][i:i + 2], 16) for i in (1, 3, 5))
        assert r0 > g0 and r0 > b0, cs[0]
        EST["cores"] = cs

    def test_escolher_cor_sugerida(self, esc):
        c = EST["cores"][-1]
        assert requests.post(f"{BASE}/office/marca", json={"cor": c}, headers=esc, timeout=30).status_code == 200
        g = requests.get(f"{BASE}/office/marca", headers=esc, timeout=30).json()
        assert g["ativa"] is True and g["cor"] == c and g["tem_logo"] is True and g["cores_sugeridas"] == EST["cores"], g
        EST["cor"] = c

    def test_pdf_com_marca(self, esc):
        pdf = _arquivo(esc, "pdf")
        open("/tmp/it138_marca.pdf", "wb").write(pdf)
        t = _pdf_texto(pdf)
        assert _office_name() in t[:300], t[:300]
        assert _pdf_imgs(pdf) >= 1
        assert not t.startswith("Aposentei")

    def test_docx_com_marca(self, esc):
        from docx import Document
        raw = _arquivo(esc, "docx")
        open("/tmp/it138_marca.docx", "wb").write(raw)
        d = Document(io.BytesIO(raw))
        hp = d.sections[0].header.paragraphs[0]
        assert _office_name() in hp.text
        assert hp._p.xpath(".//pic:pic"), "logo ausente no cabeçalho do Word"
        run = next(r for r in hp.runs if _office_name() in r.text)
        assert str(run.font.color.rgb) == EST["cor"].lstrip("#").upper()

    def test_logo_invalida_400(self, esc):
        assert requests.post(f"{BASE}/office/marca/logo", files={"file": ("x.png", b"naoimagem", "image/png")}, headers=esc, timeout=30).status_code == 400

    def test_peca_do_cliente_sem_marca_escritorio(self, cli):
        r = requests.post(f"{BASE}/pecas/{S['peca_id']}/validar", json={"nome": "TEST_ It133 UI c", "aceite": True}, headers=cli, timeout=60)
        assert r.status_code in (200, 409), r.text
        pdf = _arquivo(cli, "pdf", S["peca_id"], office=False)
        t = _pdf_texto(pdf)
        assert _office_name() not in t
        from docx import Document
        d = Document(io.BytesIO(_arquivo(cli, "docx", S["peca_id"], office=False)))
        assert _office_name() not in " ".join(p.text for p in d.sections[0].header.paragraphs)
        EST["cli_txt"] = t


# --- Curadoria real
class TestCuradoria:
    def test_propostas(self, adm):
        d = requests.get(f"{BASE}/admin/base-curada/propostas", headers=adm, timeout=30).json()
        est = {(x["tipo"], x["codigo"]): x["estado"] for x in d["itens"]}
        assert d["atos_citaveis"] == 12 and d["teses_citaveis"] == 39
        assert sum(1 for (t, _), e in est.items() if t == "tese" and e == "aprovada") == 39
        for c in ("AT-01", "AT-02", "AT-03", "AT-04", "AT-05", "AT-06", "AT-10", "AT-12", "AT-14", "AT-15", "AT-16"):
            assert est[("ato", c)] == "aprovada", c
        for c in ("AT-07", "AT-08", "AT-09", "AT-11"):
            assert est[("ato", c)] == "sem_rascunho", c

    def test_saude(self, adm):
        r = requests.get(f"{BASE}/admin/base-curada/saude", headers=adm, timeout=60)
        assert r.status_code == 200 and r.json()["contagem"]["atos_citaveis"] == 12, r.text[:300]

    def test_recurso_cita_atos_sem_codigos(self, cli):
        t = EST.get("cli_txt") or _pdf_texto(_arquivo(cli, "pdf", S["peca_id"], office=False))
        p = DB.pecas.find_one({"peca_id": S["peca_id"]}, {"_id": 0, "secoes": 1, "teses_usadas": 1, "degradado": 1})
        corpo = "\n".join(y for s in p["secoes"] for y in s["paragrafos"])
        print("teses_usadas", p.get("teses_usadas"), "degradado", p.get("degradado"))
        EST["corpo"] = corpo
        cod = re.findall(r"\b(?:AT|CF|PAR|RV|TR)-\d{2}\b", corpo + "\n" + t)
        assert not cod, cod

    def test_recurso_cita_lei_8213_ou_in_128(self):
        corpo = EST["corpo"]
        assert re.search(r"8\.213|IN\s*(PRES/INSS\s*)?(n[ºo°.]*\s*)?128|Instrução Normativa.{0,30}128", corpo), corpo[-700:]


# --- Exigência: prazo e avisos
def _avisar():
    code = "import asyncio, server; asyncio.run(server._exigencias_avisar())"
    r = subprocess.run([sys.executable, "-c", code], cwd="/app/backend", capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-1500:]


def _n_avisos():
    return DB.notifications.count_documents({"user_id": S["uid"], "title": "Prazo da exigência do INSS"})


class TestExigenciaPrazo:
    def test_criar_exigencia_prazo_ate(self, cli):
        r = requests.post(f"{BASE}/pecas/{S['peca_id']}/exigencia", data={"texto": TEXTO}, headers=cli, timeout=200)
        assert r.status_code == 200, r.text
        d = r.json()
        EST["ex"] = d
        hoje = datetime.now(TZ).date()
        assert d["prazo_dias"] == 30 and d["prazo_ate"] == (hoje + timedelta(days=30)).isoformat(), d.get("prazo_ate")
        assert d["avisos"] == [] and d["cumprida_em"] is None

    def test_aviso_5_dias_sem_duplicar(self):
        DB.notifications.delete_many({"user_id": S["uid"], "title": "Prazo da exigência do INSS"})
        pa = (datetime.now(TZ).date() + timedelta(days=5)).isoformat()
        DB.pecas.update_one({"peca_id": S["peca_id"], "exigencias.id": EST["ex"]["id"]}, {"$set": {"exigencias.$.prazo_ate": pa}})
        _avisar()
        assert _n_avisos() == 1
        n = DB.notifications.find_one({"user_id": S["uid"], "title": "Prazo da exigência do INSS"}, {"_id": 0})
        print(n["body"])
        assert "5 dias" in n["body"] and n["kind"] == "prazo"
        _avisar()
        assert _n_avisos() == 1
        ex = next(x for x in DB.pecas.find_one({"peca_id": S["peca_id"]})["exigencias"] if x["id"] == EST["ex"]["id"])
        assert ex["avisos"] == [5]

    def test_dia_fora_da_lista_nao_avisa(self):
        pa = (datetime.now(TZ).date() + timedelta(days=7)).isoformat()
        DB.pecas.update_one({"peca_id": S["peca_id"], "exigencias.id": EST["ex"]["id"]}, {"$set": {"exigencias.$.prazo_ate": pa}})
        _avisar()
        assert _n_avisos() == 1

    def test_cumprida_para_avisos(self, cli):
        assert requests.post(f"{BASE}/pecas/{S['peca_id']}/exigencia/ex_naoexiste/cumprida", headers=cli, timeout=30).status_code == 404
        r = requests.post(f"{BASE}/pecas/{S['peca_id']}/exigencia/{EST['ex']['id']}/cumprida", headers=cli, timeout=30)
        assert r.status_code == 200 and r.json()["ok"] is True
        rows = requests.get(f"{BASE}/pecas", headers=cli, timeout=30).json()
        ex = next(x for x in next(p for p in rows if p["peca_id"] == S["peca_id"])["exigencias"] if x["id"] == EST["ex"]["id"])
        assert ex["cumprida_em"]
        pa = (datetime.now(TZ).date() + timedelta(days=2)).isoformat()
        DB.pecas.update_one({"peca_id": S["peca_id"], "exigencias.id": EST["ex"]["id"]}, {"$set": {"exigencias.$.prazo_ate": pa}})
        _avisar()
        assert _n_avisos() == 1

    def test_cumprida_outro_usuario_404(self, esc):
        r = requests.post(f"{BASE}/pecas/{S['peca_id']}/exigencia/{EST['ex']['id']}/cumprida", headers=esc, timeout=30)
        assert r.status_code == 404
